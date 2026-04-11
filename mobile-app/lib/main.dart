import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import 'screens/websocket_screen.dart';
import 'services/app_config.dart';

// Firebase and backend config is loaded from assets/config.json at startup.
// Copy assets/config.example.json → assets/config.json and fill in your values.

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await AppConfig.load();
  // Android reads FirebaseOptions from google-services.json (no options needed).
  // iOS has no equivalent, so we pass options from config.json explicitly.
  await Firebase.initializeApp(
    options: defaultTargetPlatform == TargetPlatform.iOS
        ? AppConfig.instance.firebaseIosOptions
        : null,
  );
  runApp(const PipecatDemoApp());
}

class PipecatDemoApp extends StatelessWidget {
  const PipecatDemoApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Pipecat Demo',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF7C3AED),
          brightness: Brightness.dark,
        ),
        useMaterial3: true,
      ),
      home: const WebSocketScreen(),
    );
  }
}
