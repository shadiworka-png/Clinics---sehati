import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';

/// A push message as the app needs it: which appointment it is about, and its text.
class PushMessage {
  const PushMessage({this.appointmentId, this.kind, this.title, this.body});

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

/// Push behind an interface: Firebase on phones that have it configured, nothing otherwise
/// (SMS still reaches the patient), and a fake in tests.
///
/// Firebase identifies the app on this phone by its installation id (FID): [register]
/// makes it reachable and [onRegistered] gives the id to send to the server.
abstract class PushClient {
  bool get available;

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
  static const appId = String.fromEnvironment('FIREBASE_APP_ID');
  static const projectId = String.fromEnvironment('FIREBASE_PROJECT_ID');
  static const senderId = String.fromEnvironment('FIREBASE_SENDER_ID');

  static bool get configured =>
      apiKey.isNotEmpty &&
      appId.isNotEmpty &&
      projectId.isNotEmpty &&
      senderId.isNotEmpty;

  static FirebaseOptions get options => const FirebaseOptions(
    apiKey: apiKey,
    appId: appId,
    projectId: projectId,
    messagingSenderId: senderId,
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
      // e.g. no Google Play services on this phone: SMS covers it.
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
