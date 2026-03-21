import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:firebase_core/firebase_core.dart';

/// Loads configuration from assets/config.json at startup.
///
/// Copy config.example.json → config.json and fill in your values.
/// config.json is gitignored so credentials never end up in source control.
class AppConfig {
  AppConfig._({
    required this.backendUrl,
    required this.firebaseAndroidOptions,
    required this.firebaseIosOptions,
  });

  final String backendUrl;
  final FirebaseOptions firebaseAndroidOptions;
  final FirebaseOptions firebaseIosOptions;

  static AppConfig? _instance;
  static AppConfig get instance {
    assert(_instance != null, 'AppConfig.load() must be called before use');
    return _instance!;
  }

  static Future<void> load() async {
    final raw = await rootBundle.loadString('assets/config.json');
    final json = jsonDecode(raw) as Map<String, dynamic>;

    _instance = AppConfig._(
      backendUrl: json['backend_url'] as String,
      firebaseAndroidOptions: FirebaseOptions(
        apiKey: json['firebase_android_api_key'] as String,
        appId: json['firebase_android_app_id'] as String,
        messagingSenderId: json['firebase_messaging_sender_id'] as String,
        projectId: json['firebase_project_id'] as String,
        databaseURL: json['firebase_database_url'] as String,
        storageBucket: json['firebase_storage_bucket'] as String,
      ),
      firebaseIosOptions: FirebaseOptions(
        apiKey: json['firebase_ios_api_key'] as String,
        appId: json['firebase_ios_app_id'] as String,
        messagingSenderId: json['firebase_messaging_sender_id'] as String,
        projectId: json['firebase_project_id'] as String,
        databaseURL: json['firebase_database_url'] as String,
        storageBucket: json['firebase_storage_bucket'] as String,
        iosBundleId: json['firebase_ios_bundle_id'] as String,
      ),
    );
  }
}
