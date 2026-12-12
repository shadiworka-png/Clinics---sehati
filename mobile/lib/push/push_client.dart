import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';

/// A push message as the app needs it: which appointment it is about, and its text.
class PushMessage {
  const PushMessage({this.appointmentId, this.kind, this.title, this.body});

  /// From a plain map (Huawei Push Kit delivers data and text this way).
  factory PushMessage.fromMap(Map<Object?, Object?> map) => PushMessage(
    appointmentId: int.tryParse(map['appointment']?.toString() ?? ''),
    kind: map['kind']?.toString(),
    title: map['title']?.toString(),
    body: map['body']?.toString(),
  );

  factory PushMessage.fromRemote(RemoteMessage message) => PushMessage(
    appointmentId: int.tryParse(message.data['appointment']?.toString() ?? ''),
    kind: message.data['kind']?.toString(),
    title: message.notification?.title,
    body: message.notification?.body,
  );

  final int? appointmentId;
  final String? kind;
  final String? title;
  final String? body;
}

/// Push behind an interface: Firebase in the Google Play and App Store builds, Huawei Push Kit
/// in the AppGallery build (see hms_push_client.dart), nothing when neither is configured (SMS
/// still reaches the patient), and a fake in tests.
///
/// The push service identifies the app on this phone by an id (Firebase installation id, or
/// Push Kit token): [register] makes it reachable and [onRegistered] gives the id to send to
/// the server.
abstract class PushClient {
  bool get available;

  /// Which push service the server must use for this phone: android, ios or huawei.
  String get platform;

  /// Asks Android 13+ for permission to show notifications. True when allowed.
  Future<bool> requestPermission();
  Future<void> register();
  Stream<String> get onRegistered;
  Future<void> unregister();

  /// Messages that arrive while the app is open (Android does not show them then).
  Stream<PushMessage> get onForeground;

  /// The patient tapped a notification while the app was in the background.
  Stream<PushMessage> get onOpened;

  /// The notification that started the app, if any.
  Future<PushMessage?> initialMessage();
}

class NoPushClient implements PushClient {
  const NoPushClient();

  @override
  bool get available => false;
  @override
  String get platform => 'android';
  @override
  Future<bool> requestPermission() async => false;
  @override
  Future<void> register() async {}
  @override
  Stream<String> get onRegistered => const Stream.empty();
  @override
  Future<void> unregister() async {}
  @override
  Stream<PushMessage> get onForeground => const Stream.empty();
  @override
  Stream<PushMessage> get onOpened => const Stream.empty();
  @override
  Future<PushMessage?> initialMessage() async => null;
}

/// Firebase settings are passed at build time (`--dart-define=FIREBASE_*`), so no
/// google-services.json lives in the repository. Without them push is simply off.
class FirebaseSettings {
  const FirebaseSettings._();

  static const apiKey = String.fromEnvironment('FIREBASE_API_KEY');
  static const androidAppId = String.fromEnvironment('FIREBASE_APP_ID');

  /// The iPhone app has its own Firebase app id (1:...:ios:...).
  static const iosAppId = String.fromEnvironment('FIREBASE_IOS_APP_ID');
  static String get appId => _isIos ? iosAppId : androidAppId;
  static bool get _isIos => defaultTargetPlatform == TargetPlatform.iOS;
  static const projectId = String.fromEnvironment('FIREBASE_PROJECT_ID');
  static const senderId = String.fromEnvironment('FIREBASE_SENDER_ID');

  static bool get configured =>
      apiKey.isNotEmpty &&
      appId.isNotEmpty &&
      projectId.isNotEmpty &&
      senderId.isNotEmpty;

  static FirebaseOptions get options => FirebaseOptions(
    apiKey: apiKey,
    appId: appId,
    projectId: projectId,
    messagingSenderId: senderId,
    iosBundleId: _isIos ? 'ye.sehati.patient' : null,
  );
}

class FirebasePushClient implements PushClient {
  FirebasePushClient._();

  /// Starts Firebase when it is configured; returns [NoPushClient] otherwise or on failure.
  static Future<PushClient> start() async {
    if (!FirebaseSettings.configured) return const NoPushClient();
    try {
      await Firebase.initializeApp(options: FirebaseSettings.options);
      return FirebasePushClient._();
    } on Object {
      return const NoPushClient();
    }
  }

  FirebaseMessaging get _messaging => FirebaseMessaging.instance;

  @override
  bool get available => true;

  @override
  String get platform =>
      defaultTargetPlatform == TargetPlatform.iOS ? 'ios' : 'android';

  @override
  Future<bool> requestPermission() async {
    final settings = await _messaging.requestPermission();
    return settings.authorizationStatus == AuthorizationStatus.authorized ||
        settings.authorizationStatus == AuthorizationStatus.provisional;
  }

  @override
  Future<void> register() async {
    try {
      await _messaging.register();
    } on Object {
      // e.g. no Google Play services (or no APNs on iPhone): SMS covers it.
    }
  }

  @override
  Stream<String> get onRegistered => _messaging.onRegistered;

  @override
  Future<void> unregister() async {
    try {
      await _messaging.unregister();
    } on Object {
      // Nothing to undo.
    }
  }

  @override
  Stream<PushMessage> get onForeground =>
      FirebaseMessaging.onMessage.map(PushMessage.fromRemote);

  @override
  Stream<PushMessage> get onOpened =>
      FirebaseMessaging.onMessageOpenedApp.map(PushMessage.fromRemote);

  @override
  Future<PushMessage?> initialMessage() async {
    final message = await _messaging.getInitialMessage();
    return message == null ? null : PushMessage.fromRemote(message);
  }
}
