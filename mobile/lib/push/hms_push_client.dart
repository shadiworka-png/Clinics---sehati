import 'dart:async';

import 'package:flutter/services.dart';

import 'push_client.dart';

/// Huawei Push Kit, for the AppGallery build (flavor "huawei").
///
/// Huawei phones sold since 2019 have no Google services, so Firebase cannot reach them.
/// The Push Kit SDK lives only in the huawei flavor's native code
/// (android/app/src/huawei/kotlin/.../StorePush.kt), which talks to this class over
/// "sehati/hms_push" (calls) and "sehati/hms_push/events" (token, message, opened).
/// The Google Play build has no such code, so [start] returns [NoPushClient] there.
class HmsPushClient implements PushClient {
  HmsPushClient._(this._channel, Stream<Object?> events) {
    _events = events.asBroadcastStream();
  }

  /// For tests: the same client over channels a test answers.
  HmsPushClient.forTest(this._channel, Stream<Object?> events) {
    _events = events.asBroadcastStream();
  }

  static const _calls = MethodChannel('sehati/hms_push');
  static const _eventChannel = EventChannel('sehati/hms_push/events');

  final MethodChannel _channel;
  late final Stream<Object?> _events;

  /// Push Kit when this phone has HMS Core and the build carries the AppGallery app id;
  /// [NoPushClient] otherwise (SMS still covers every notification).
  static Future<PushClient> start() async {
    try {
      final ok = await _calls.invokeMethod<bool>('available') ?? false;
      if (!ok) return const NoPushClient();
      return HmsPushClient._(_calls, _eventChannel.receiveBroadcastStream());
    } on MissingPluginException {
      return const NoPushClient();
    } on PlatformException {
      return const NoPushClient();
    }
  }

  Stream<Map<Object?, Object?>> _ofType(String type) => _events
      .where((e) => e is Map && e['type'] == type)
      .map((e) => e! as Map<Object?, Object?>);

  @override
  bool get available => true;

  @override
  String get platform => 'huawei';

  @override
  Future<bool> requestPermission() async {
    try {
      return await _channel.invokeMethod<bool>('requestPermission') ?? false;
    } on PlatformException {
      return false;
    }
  }

  @override
  Future<void> register() async {
    try {
      // The token may come back at once or later through the events stream.
      await _channel.invokeMethod<void>('register');
    } on PlatformException {
      // HMS Core missing or out of date: SMS covers it.
    }
  }

  @override
  Stream<String> get onRegistered =>
      _ofType('token')
          .map((e) => e['token']?.toString() ?? '')
          .where((t) => t.isNotEmpty);

  @override
  Future<void> unregister() async {
    try {
      await _channel.invokeMethod<void>('unregister');
    } on PlatformException {
      // Nothing to undo.
    }
  }

  @override
  Stream<PushMessage> get onForeground =>
      _ofType('message').map(PushMessage.fromMap);

  @override
  Stream<PushMessage> get onOpened =>
      _ofType('opened').map(PushMessage.fromMap);

  @override
  Future<PushMessage?> initialMessage() async {
    try {
      final map = await _channel.invokeMapMethod<Object?, Object?>(
        'initialMessage',
      );
      return map == null ? null : PushMessage.fromMap(map);
    } on PlatformException {
      return null;
    }
  }
}
