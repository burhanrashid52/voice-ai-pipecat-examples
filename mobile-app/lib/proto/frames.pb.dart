// Hand-written Dart equivalent of pipecat/frames/frames.proto
// Mirrors the Protobuf schema used by ProtobufFrameSerializer on the backend.
//
// Wire format (proto3, package pipecat):
//
//   message AudioRawFrame { uint64 id=1; string name=2; bytes audio=3;
//                            uint32 sample_rate=4; uint32 num_channels=5; }
//   message Frame { oneof frame { AudioRawFrame audio = 2; ... } }
//
// We only need AudioRawFrame for this example, so we implement a minimal
// hand-rolled encoder/decoder rather than pulling in the full protoc toolchain.

import 'dart:typed_data';

// ---------------------------------------------------------------------------
// Minimal Protobuf helpers
// ---------------------------------------------------------------------------

/// Write a varint to [out].
void _writeVarint(List<int> out, int value) {
  while (value > 0x7F) {
    out.add((value & 0x7F) | 0x80);
    value >>= 7;
  }
  out.add(value & 0x7F);
}

/// Write a Protobuf field tag (field_number << 3 | wire_type).
void _writeTag(List<int> out, int fieldNumber, int wireType) {
  _writeVarint(out, (fieldNumber << 3) | wireType);
}

/// Write a length-delimited field (wire type 2).
void _writeLengthDelimited(List<int> out, int fieldNumber, List<int> data) {
  _writeTag(out, fieldNumber, 2);
  _writeVarint(out, data.length);
  out.addAll(data);
}

/// Write a varint field (wire type 0).
void _writeVarintField(List<int> out, int fieldNumber, int value) {
  if (value == 0) return; // proto3: skip defaults
  _writeTag(out, fieldNumber, 0);
  _writeVarint(out, value);
}

/// Read a varint from [data] starting at [offset]. Returns [value, newOffset].
(int, int) _readVarint(Uint8List data, int offset) {
  int result = 0;
  int shift = 0;
  while (true) {
    final b = data[offset++];
    result |= (b & 0x7F) << shift;
    if ((b & 0x80) == 0) break;
    shift += 7;
  }
  return (result, offset);
}

// ---------------------------------------------------------------------------
// AudioRawFrame
// ---------------------------------------------------------------------------

class AudioRawFrame {
  final Uint8List audio;
  final int sampleRate;
  final int numChannels;

  const AudioRawFrame({
    required this.audio,
    this.sampleRate = 16000,
    this.numChannels = 1,
  });

  /// Encode as the `audio` field (field 3) bytes of AudioRawFrame.
  List<int> _encodeFields() {
    final out = <int>[];
    // field 3: bytes audio
    _writeLengthDelimited(out, 3, audio);
    // field 4: uint32 sample_rate
    _writeVarintField(out, 4, sampleRate);
    // field 5: uint32 num_channels
    _writeVarintField(out, 5, numChannels);
    return out;
  }
}

// ---------------------------------------------------------------------------
// Frame (oneof)
// ---------------------------------------------------------------------------

/// Encodes an AudioRawFrame wrapped in a Frame oneof (audio = field 2).
Uint8List encodeAudioFrame(AudioRawFrame audioFrame) {
  final inner = audioFrame._encodeFields();
  final out = <int>[];
  // Frame.audio is field 2, wire type 2 (length-delimited)
  _writeLengthDelimited(out, 2, inner);
  return Uint8List.fromList(out);
}

/// Decodes a Frame message and returns the audio bytes if it contains an
/// AudioRawFrame, or null otherwise.
Uint8List? decodeAudioBytes(Uint8List data) {
  int offset = 0;
  while (offset < data.length) {
    final (tag, o1) = _readVarint(data, offset);
    offset = o1;
    final fieldNumber = tag >> 3;
    final wireType = tag & 0x7;

    if (wireType == 0) {
      // varint — skip
      final (_, o2) = _readVarint(data, offset);
      offset = o2;
    } else if (wireType == 2) {
      // length-delimited
      final (length, o2) = _readVarint(data, offset);
      offset = o2;
      final payload = data.sublist(offset, offset + length);
      offset += length;

      if (fieldNumber == 2) {
        // AudioRawFrame — extract the audio bytes (field 3)
        return _extractAudioField(payload);
      }
      // else: skip other oneof variants (text=1, transcription=3, message=4)
    } else {
      // Unsupported wire type — bail out
      break;
    }
  }
  return null;
}

/// Extract `bytes audio` (field 3) from a serialized AudioRawFrame.
Uint8List? _extractAudioField(Uint8List data) {
  int offset = 0;
  while (offset < data.length) {
    final (tag, o1) = _readVarint(data, offset);
    offset = o1;
    final fieldNumber = tag >> 3;
    final wireType = tag & 0x7;

    if (wireType == 0) {
      final (_, o2) = _readVarint(data, offset);
      offset = o2;
    } else if (wireType == 2) {
      final (length, o2) = _readVarint(data, offset);
      offset = o2;
      final payload = data.sublist(offset, offset + length);
      offset += length;
      if (fieldNumber == 3) {
        return payload; // audio bytes (raw PCM or WAV)
      }
    } else {
      break;
    }
  }
  return null;
}
