import 'dart:convert';
import 'package:http/http.dart' as http;

import 'app_config.dart';

class WebSocketBotInfo {
  final String wsUrl;
  final String sessionId;

  const WebSocketBotInfo({required this.wsUrl, required this.sessionId});

  factory WebSocketBotInfo.fromJson(Map<String, dynamic> json) {
    return WebSocketBotInfo(
      wsUrl: json['ws_url'] as String,
      sessionId: json['session_id'] as String,
    );
  }
}

Future<WebSocketBotInfo> getBot05Info() async {
  final base = AppConfig.instance.backendUrl;
  final res = await http.get(Uri.parse('$base/api/websocket-bot/info'));
  if (res.statusCode != 200) {
    throw Exception('Failed to fetch bot info: ${res.body}');
  }
  return WebSocketBotInfo.fromJson(
    jsonDecode(res.body) as Map<String, dynamic>,
  );
}
