import 'dart:async';

import 'package:firebase_database/firebase_database.dart';

/// A single transcript message.
class TranscriptMessage {
  final String role; // "user" | "assistant"
  final String text;
  final int ts; // milliseconds since epoch

  const TranscriptMessage({
    required this.role,
    required this.text,
    required this.ts,
  });

  factory TranscriptMessage.fromMap(Map<dynamic, dynamic> map) {
    return TranscriptMessage(
      role: map['role'] as String? ?? 'assistant',
      text: map['text'] as String? ?? '',
      ts: (map['ts'] as num?)?.toInt() ?? 0,
    );
  }
}

/// Subscribes to `sessions/<sessionId>/messages` in Firebase Realtime DB
/// and exposes a [Stream<List<TranscriptMessage>>].
class FirebaseTranscriptService {
  final String sessionId;

  FirebaseTranscriptService(this.sessionId);

  Stream<List<TranscriptMessage>> get messages {
    final ref = FirebaseDatabase.instance.ref('sessions/$sessionId/messages');
    return ref.onValue.map((event) {
      final data = event.snapshot.value;
      if (data == null) return <TranscriptMessage>[];
      final map = data as Map<dynamic, dynamic>;
      final list = map.values
          .whereType<Map>()
          .map((m) => TranscriptMessage.fromMap(m))
          .toList();
      list.sort((a, b) => a.ts.compareTo(b.ts));
      return list;
    });
  }
}
