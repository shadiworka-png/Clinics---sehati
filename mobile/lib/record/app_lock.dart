import 'dart:convert';
import 'dart:math';

import 'package:crypto/crypto.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:local_auth/local_auth.dart';
import 'package:material_ui/material_ui.dart';

import '../app/providers.dart';
import '../auth/auth_controller.dart';
import '../app/settings_store.dart';

/// App lock for medical screens (SPEC §10 decision 7): a 4-digit PIN, with fingerprint where
/// the phone has one, asked when a medical screen opens and again after 5 minutes in the
/// background. Five wrong PINs sign the account out.
const lockAfterBackground = Duration(minutes: 5);
const maxPinAttempts = 5;
const _pinKey = 'lock.pin';

/// Fingerprint/face behind an interface so tests can fake it.
abstract class BiometricAuth {
  Future<bool> available();
  Future<bool> authenticate(String reason);
}

class LocalBiometricAuth implements BiometricAuth {
  final _auth = LocalAuthentication();

  @override
  Future<bool> available() async {
    try {
      return await _auth.canCheckBiometrics &&
          (await _auth.getAvailableBiometrics()).isNotEmpty;
    } on Object {
      return false;
    }
  }

  @override
  Future<bool> authenticate(String reason) async {
    try {
      return await _auth.authenticate(
        localizedReason: reason,
        biometricOnly: true,
      );
    } on Object {
      return false;
    }
  }
}

final biometricAuthProvider = Provider<BiometricAuth>(
  (ref) => LocalBiometricAuth(),
);

/// Blocks screenshots and the recent-apps preview (Android FLAG_SECURE) on medical screens.
abstract class SecureScreen {
  Future<void> set(bool on);
}

class ChannelSecureScreen implements SecureScreen {
  static const _channel = MethodChannel('sehati/secure');

  @override
  Future<void> set(bool on) async {
    try {
      await _channel.invokeMethod<void>('set', on);
    } on MissingPluginException {
      // Not Android (or a test): nothing to do.
    } on PlatformException {
      // Never break the screen over this.
    }
  }
}

final secureScreenProvider = Provider<SecureScreen>(
  (ref) => ChannelSecureScreen(),
);

String hashPin(String pin, String salt) =>
    sha256.convert(utf8.encode('$salt:$pin')).toString();

class LockState {
  const LockState({
    required this.pinSet,
    required this.unlocked,
    this.failures = 0,
  });
  final bool? pinSet; // null while loading
  final bool unlocked;
  final int failures;

  LockState copy({bool? pinSet, bool? unlocked, int? failures}) => LockState(
    pinSet: pinSet ?? this.pinSet,
    unlocked: unlocked ?? this.unlocked,
    failures: failures ?? this.failures,
  );
}

enum PinResult { ok, wrong, tooMany }

class AppLock extends Notifier<LockState> {
  AppLifecycleListener? _lifecycle;
  DateTime? _backgroundedAt;

  /// Overridable clock for tests.
  DateTime Function() now = DateTime.now;

  SettingsStore get _store => ref.read(settingsStoreProvider);

  @override
  LockState build() {
    _lifecycle = AppLifecycleListener(
      onHide: () => _backgroundedAt ??= now(),
      onShow: _cameBack,
    );
    ref.onDispose(() => _lifecycle?.dispose());
    ref.listen(authProvider, (previous, next) {
      if (next is SignedOut) {
        state = const LockState(pinSet: false, unlocked: false);
      }
    });
    _load();
    return const LockState(pinSet: null, unlocked: false);
  }

  Future<void> _load() async {
    final stored = await _store.read(_pinKey);
    state = state.copy(pinSet: stored != null && stored.isNotEmpty);
  }

  void _cameBack() {
    final since = _backgroundedAt;
    _backgroundedAt = null;
    if (since != null && now().difference(since) >= lockAfterBackground) lock();
  }

  /// For tests and for the lifecycle: what happens when the app was away this long.
  void backgroundedFor(Duration away) {
    _backgroundedAt = now().subtract(away);
    _cameBack();
  }

  void lock() => state = state.copy(unlocked: false);

  Future<void> createPin(String pin) async {
    final salt = List.generate(
      16,
      (_) => Random.secure().nextInt(16).toRadixString(16),
    ).join();
    await _store.write(_pinKey, '$salt:${hashPin(pin, salt)}');
    state = const LockState(pinSet: true, unlocked: true);
  }

  Future<PinResult> checkPin(String pin) async {
    final stored = await _store.read(_pinKey) ?? '';
    final parts = stored.split(':');
    if (parts.length == 2 && hashPin(pin, parts[0]) == parts[1]) {
      state = state.copy(unlocked: true, failures: 0);
      return PinResult.ok;
    }
    final failures = state.failures + 1;
    state = state.copy(failures: failures);
    if (failures >= maxPinAttempts) {
      await ref.read(authProvider.notifier).logout(); // also forgets the PIN
      return PinResult.tooMany;
    }
    return PinResult.wrong;
  }

  Future<bool> unlockWithBiometrics(String reason) async {
    final ok = await ref.read(biometricAuthProvider).authenticate(reason);
    if (ok) state = state.copy(unlocked: true, failures: 0);
    return ok;
  }
}

final appLockProvider = NotifierProvider<AppLock, LockState>(AppLock.new);
