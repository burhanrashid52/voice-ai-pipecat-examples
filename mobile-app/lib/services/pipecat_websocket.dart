import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_pcm_sound/flutter_pcm_sound.dart';
import 'package:record/record.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import '../proto/frames.pb.dart';

/// State of the WebSocket bot connection.
enum BotConnectionState { disconnected, connecting, connected }

/// Manages the WebSocket connection to the Pipecat bot.
///
/// Echo prevention strategy: software half-duplex gate.
/// While the bot is playing audio we suppress mic chunks sent to the server,
/// plus a short tail after playback ends to absorb speaker reverb.
class PipecatWebSocketService extends ChangeNotifier {
  static const int _sampleRate = 16000;
  static const int _numChannels = 1;

  // How long after the last bot audio chunk to keep the mic gated (ms).
  static const int _echoTailMs = 300;

  WebSocketChannel? _channel;
  StreamSubscription? _wsSub;
  final AudioRecorder _recorder = AudioRecorder();

  BotConnectionState _state = BotConnectionState.disconnected;
  BotConnectionState get state => _state;

  // True while bot audio is playing — mic is gated during this time.
  bool _botSpeaking = false;
  Timer? _echoTailTimer;

  final _localLevelController = StreamController<double>.broadcast();
  final _remoteLevelController = StreamController<double>.broadcast();

  Stream<double> get localLevel => _localLevelController.stream;
  Stream<double> get remoteLevel => _remoteLevelController.stream;

  bool get isConnected => _state == BotConnectionState.connected;

  Future<void> connect(String wsUrl) async {
    if (_state != BotConnectionState.disconnected) return;
    _setState(BotConnectionState.connecting);
    try {
      FlutterPcmSound.setLogLevel(LogLevel.none);
      await FlutterPcmSound.setup(
        sampleRate: _sampleRate,
        channelCount: _numChannels,
      );
      // Feed threshold 0: push audio directly without waiting for a callback.
      FlutterPcmSound.setFeedThreshold(0);

      _channel = WebSocketChannel.connect(Uri.parse(wsUrl));
      await _channel!.ready;
      _setState(BotConnectionState.connected);
      _listenIncoming();
      await _startMic();
    } catch (e) {
      debugPrint('PipecatWebSocketService: connect error: $e');
      await disconnect();
    }
  }

  Future<void> disconnect() async {
    _echoTailTimer?.cancel();
    _echoTailTimer = null;
    _botSpeaking = false;
    await _recorder.stop();
    await _recorder.dispose();
    await FlutterPcmSound.release();
    await _wsSub?.cancel();
    _wsSub = null;
    await _channel?.sink.close();
    _channel = null;
    _setState(BotConnectionState.disconnected);
  }

  // ---------------------------------------------------------------------------
  // Incoming audio (server → client)
  // ---------------------------------------------------------------------------

  void _listenIncoming() {
    _wsSub = _channel!.stream.listen(
      (message) async {
        final bytes = message is Uint8List
            ? message
            : Uint8List.fromList(message as List<int>);

        final audioBytes = decodeAudioBytes(bytes);
        if (audioBytes == null || audioBytes.isEmpty) return;

        final pcm = _stripWavHeader(audioBytes);
        if (pcm.isEmpty) return;

        // Mark bot as speaking — gates the mic.
        _botSpeaking = true;
        _echoTailTimer?.cancel();

        _remoteLevelController.add(_estimateLevel(pcm));
        await FlutterPcmSound.feed(
          PcmArrayInt16.fromList(pcm.buffer.asInt16List().toList()),
        );

        // Reset the tail timer on every chunk; gate lifts _echoTailMs after
        // the last chunk arrives.
        _echoTailTimer = Timer(
          const Duration(milliseconds: _echoTailMs),
          () { _botSpeaking = false; },
        );
      },
      onDone: () => disconnect(),
      onError: (e) {
        debugPrint('PipecatWebSocketService: ws error: $e');
        disconnect();
      },
    );
  }

  Uint8List _stripWavHeader(Uint8List data) {
    if (data.length > 4 &&
        data[0] == 0x52 && data[1] == 0x49 &&
        data[2] == 0x46 && data[3] == 0x46) {
      const headerSize = 44;
      if (data.length <= headerSize) return Uint8List(0);
      return data.sublist(headerSize);
    }
    return data;
  }

  // ---------------------------------------------------------------------------
  // Outgoing audio (client → server)
  // ---------------------------------------------------------------------------

  Future<void> _startMic() async {
    final hasPermission = await _recorder.hasPermission();
    if (!hasPermission) {
      debugPrint('PipecatWebSocketService: microphone permission denied');
      return;
    }

    final stream = await _recorder.startStream(
      const RecordConfig(
        encoder: AudioEncoder.pcm16bits,
        sampleRate: _sampleRate,
        numChannels: _numChannels,
        noiseSuppress: true,
        echoCancel: true,
        autoGain: true,
        androidConfig: AndroidRecordConfig(
          audioSource: AndroidAudioSource.voiceCommunication,
          audioManagerMode: AudioManagerMode.modeInCommunication,
        ),
      ),
    );

    stream.listen((chunk) {
      if (_channel == null || _state != BotConnectionState.connected) return;

      // Drop mic chunks while the bot is speaking + echo tail.
      if (_botSpeaking) return;

      final bytes = Uint8List.fromList(chunk);
      _localLevelController.add(_estimateLevel(bytes));
      _channel!.sink.add(encodeAudioFrame(AudioRawFrame(
        audio: bytes,
        sampleRate: _sampleRate,
        numChannels: _numChannels,
      )));
    });
  }

  // ---------------------------------------------------------------------------
  // Helpers
  // ---------------------------------------------------------------------------

  void _setState(BotConnectionState s) {
    _state = s;
    notifyListeners();
  }

  double _estimateLevel(Uint8List bytes) {
    if (bytes.length < 2) return 0;
    final samples = bytes.buffer.asInt16List();
    double sum = 0;
    for (final s in samples) {
      sum += s * s;
    }
    return ((sum / samples.length) / (32768.0 * 32768.0)).clamp(0.0, 1.0);
  }

  @override
  void dispose() {
    disconnect();
    _localLevelController.close();
    _remoteLevelController.close();
    super.dispose();
  }
}
