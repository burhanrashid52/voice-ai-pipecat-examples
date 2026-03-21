import 'dart:async';

import 'package:flutter/material.dart';
import 'package:permission_handler/permission_handler.dart';

import '../services/backend_client.dart';
import '../services/pipecat_websocket.dart';
import '../services/firebase_transcript.dart';
import '../widgets/waveform_widget.dart';

enum _ScreenState { idle, fetchingInfo, connecting, active, error }

class WebSocketScreen extends StatefulWidget {
  const WebSocketScreen({super.key});

  @override
  State<WebSocketScreen> createState() => _WebSocketScreenState();
}

class _WebSocketScreenState extends State<WebSocketScreen> {
  final _wsService = PipecatWebSocketService();

  _ScreenState _state = _ScreenState.idle;
  String? _error;
  WebSocketBotInfo? _info;

  List<TranscriptMessage> _messages = [];
  StreamSubscription? _transcriptSub;

  double _localLevel = 0;
  double _remoteLevel = 0;
  StreamSubscription? _localSub;
  StreamSubscription? _remoteSub;

  @override
  void initState() {
    super.initState();
    _wsService.addListener(_onWsServiceChanged);
    _localSub = _wsService.localLevel.listen(
      (v) { if (mounted) setState(() => _localLevel = v); },
    );
    _remoteSub = _wsService.remoteLevel.listen(
      (v) { if (mounted) setState(() => _remoteLevel = v); },
    );
    // Auto-start on screen open
    _start();
  }

  void _onWsServiceChanged() {
    if (_wsService.state == BotConnectionState.disconnected &&
        _state == _ScreenState.active) {
      if (mounted) setState(() => _state = _ScreenState.idle);
    }
  }

  Future<void> _start() async {
    final micStatus = await Permission.microphone.request();
    if (!micStatus.isGranted) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Microphone permission is required')),
        );
      }
      return;
    }

    if (mounted) setState(() { _state = _ScreenState.fetchingInfo; _error = null; });

    WebSocketBotInfo info;
    try {
      info = await getBot05Info();
    } catch (e) {
      if (mounted) {
        setState(() { _state = _ScreenState.error; _error = e.toString(); });
      }
      return;
    }

    if (!mounted) return;
    setState(() { _info = info; _state = _ScreenState.connecting; });

    // Subscribe to Firebase transcript
    _transcriptSub = FirebaseTranscriptService(info.sessionId)
        .messages
        .listen((msgs) { if (mounted) setState(() => _messages = msgs); });

    // Connect to the WebSocket bot
    await _wsService.connect(info.wsUrl);
    if (mounted) setState(() => _state = _ScreenState.active);
  }

  Future<void> _disconnect() async {
    await _transcriptSub?.cancel();
    _transcriptSub = null;
    await _wsService.disconnect();
    if (mounted) {
      setState(() {
        _info = null;
        _messages = [];
        _state = _ScreenState.idle;
      });
    }
  }

  @override
  void dispose() {
    _wsService.removeListener(_onWsServiceChanged);
    _wsService.dispose();
    _localSub?.cancel();
    _remoteSub?.cancel();
    _transcriptSub?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF16171D),
      appBar: AppBar(
        backgroundColor: const Color(0xFF16171D),
        title: const Text(
          'Example 05 — WebSocket',
          style: TextStyle(color: Colors.white, fontSize: 17),
        ),
        iconTheme: const IconThemeData(color: Colors.white),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Raw WebSocket transport — no Daily.co. '
              'Connects to the always-on bot automatically.',
              style: TextStyle(color: Color(0xFF9CA3AF), fontSize: 13),
            ),
            const SizedBox(height: 28),
            _buildBody(),
          ],
        ),
      ),
    );
  }

  Widget _buildBody() {
    switch (_state) {
      case _ScreenState.idle:
        return _primaryButton('Connect', _start);

      case _ScreenState.fetchingInfo:
        return _loadingRow('Fetching bot info…');

      case _ScreenState.connecting:
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _infoCard(connected: false),
            const SizedBox(height: 16),
            _loadingRow('Connecting to WebSocket…'),
          ],
        );

      case _ScreenState.active:
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _infoCard(connected: true),
            const SizedBox(height: 24),
            _waveformCard(),
            const SizedBox(height: 24),
            _dangerButton('Disconnect', _disconnect),
            if (_messages.isNotEmpty) ...[
              const SizedBox(height: 32),
              _transcriptSection(),
            ],
          ],
        );

      case _ScreenState.error:
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: const Color(0xFF450A0A),
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: const Color(0xFF7F1D1D)),
              ),
              child: Text(
                _error ?? 'Unknown error',
                style: const TextStyle(color: Color(0xFFFCA5A5), fontSize: 13),
              ),
            ),
            const SizedBox(height: 16),
            _primaryButton('Retry', _start),
          ],
        );
    }
  }

  Widget _infoCard({required bool connected}) {
    final info = _info!;
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF1F2937),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: const Color(0xFF374151)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 8, height: 8,
                decoration: BoxDecoration(
                  color: connected ? const Color(0xFF22C55E) : const Color(0xFFFBBF24),
                  shape: BoxShape.circle,
                ),
              ),
              const SizedBox(width: 8),
              Text(
                connected ? 'Connected' : 'Connecting…',
                style: TextStyle(
                  color: connected ? const Color(0xFFD1FAE5) : const Color(0xFFFEF3C7),
                  fontSize: 13,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          _infoRow('WebSocket', info.wsUrl),
          const SizedBox(height: 6),
          _infoRow('Session ID', info.sessionId),
        ],
      ),
    );
  }

  Widget _infoRow(String label, String value) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SizedBox(
          width: 80,
          child: Text(label,
              style: const TextStyle(color: Color(0xFF6B7280), fontSize: 12)),
        ),
        Expanded(
          child: Text(
            value,
            style: const TextStyle(
              color: Color(0xFFC4B5FD),
              fontFamily: 'monospace',
              fontSize: 12,
            ),
          ),
        ),
      ],
    );
  }

  Widget _waveformCard() {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 24, horizontal: 20),
      decoration: BoxDecoration(
        color: const Color(0xFF1F2937),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFF374151)),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceAround,
        children: [
          WaveformWidget(
            level: _localLevel,
            active: _localLevel > 0.01,
            label: 'YOU',
            color: const Color(0xFF7C3AED),
          ),
          Container(width: 1, height: 60, color: const Color(0xFF374151)),
          WaveformWidget(
            level: _remoteLevel,
            active: _remoteLevel > 0.01,
            label: 'BOT',
            color: const Color(0xFF2563EB),
          ),
        ],
      ),
    );
  }

  Widget _transcriptSection() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text('LIVE TRANSCRIPT',
            style: TextStyle(
              color: Color(0xFF6B7280), fontSize: 11,
              fontWeight: FontWeight.w600, letterSpacing: 1.2,
            )),
        const SizedBox(height: 12),
        ..._messages.map(_buildMessage),
      ],
    );
  }

  Widget _buildMessage(TranscriptMessage msg) {
    final isUser = msg.role == 'user';
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            isUser ? 'YOU' : 'BOT',
            style: TextStyle(
              color: isUser ? const Color(0xFF6B7280) : const Color(0xFF7C3AED),
              fontSize: 10, fontWeight: FontWeight.w700, letterSpacing: 0.8,
            ),
          ),
          const SizedBox(height: 2),
          Text(msg.text,
              style: const TextStyle(color: Color(0xFFE5E7EB), fontSize: 14)),
        ],
      ),
    );
  }

  Widget _loadingRow(String label) {
    return Row(
      children: [
        const SizedBox(
          width: 16, height: 16,
          child: CircularProgressIndicator(strokeWidth: 2, color: Color(0xFF7C3AED)),
        ),
        const SizedBox(width: 12),
        Text(label, style: const TextStyle(color: Color(0xFF9CA3AF))),
      ],
    );
  }

  Widget _primaryButton(String label, VoidCallback onTap) {
    return SizedBox(
      width: double.infinity,
      child: ElevatedButton(
        onPressed: onTap,
        style: ElevatedButton.styleFrom(
          backgroundColor: const Color(0xFF7C3AED),
          foregroundColor: Colors.white,
          padding: const EdgeInsets.symmetric(vertical: 14),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
        ),
        child: Text(label,
            style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15)),
      ),
    );
  }

  Widget _dangerButton(String label, VoidCallback onTap) {
    return SizedBox(
      width: double.infinity,
      child: ElevatedButton(
        onPressed: onTap,
        style: ElevatedButton.styleFrom(
          backgroundColor: const Color(0xFFB91C1C),
          foregroundColor: Colors.white,
          padding: const EdgeInsets.symmetric(vertical: 14),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
        ),
        child: Text(label,
            style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 15)),
      ),
    );
  }
}
