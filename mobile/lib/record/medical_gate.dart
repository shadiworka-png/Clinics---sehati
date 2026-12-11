import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../app/theme.dart';
import '../l10n/gen/app_localizations.dart';
import '../widgets/error_banner.dart';
import 'app_lock.dart';

/// Wraps every medical screen: blocks screenshots while it is open and asks for the PIN
/// (or fingerprint) until the app lock is open.
class MedicalGate extends ConsumerStatefulWidget {
  const MedicalGate({super.key, required this.child});
  final Widget child;

  @override
  ConsumerState<MedicalGate> createState() => _MedicalGateState();
}

class _MedicalGateState extends ConsumerState<MedicalGate> {
  late final SecureScreen _secure;

  @override
  void initState() {
    super.initState();
    _secure = ref.read(secureScreenProvider);
    unawaited(_secure.set(true));
  }

  @override
  void dispose() {
    unawaited(_secure.set(false));
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final lock = ref.watch(appLockProvider);
    if (lock.pinSet == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    if (lock.unlocked) return widget.child;
    return LockView(create: lock.pinSet == false);
  }
}

class LockView extends ConsumerStatefulWidget {
  const LockView({super.key, required this.create});
  final bool create;

  @override
  ConsumerState<LockView> createState() => _LockViewState();
}

class _LockViewState extends ConsumerState<LockView> {
  final _controller = TextEditingController();
  String? _first; // while creating: the PIN typed the first time
  String? _error;
  bool _biometrics = false;

  @override
  void initState() {
    super.initState();
    if (!widget.create) unawaited(_offerBiometrics());
  }

  Future<void> _offerBiometrics() async {
    final available = await ref.read(biometricAuthProvider).available();
    if (!mounted || !available) return;
    setState(() => _biometrics = true);
    await _useBiometrics();
  }

  Future<void> _useBiometrics() async {
    final t = AppLocalizations.of(context);
    await ref.read(appLockProvider.notifier).unlockWithBiometrics(t.lockReason);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _entered(String pin) async {
    if (pin.length != 4) return;
    final t = AppLocalizations.of(context);
    final lock = ref.read(appLockProvider.notifier);
    _controller.clear();
    if (widget.create) {
      if (_first == null) {
        setState(() {
          _first = pin;
          _error = null;
        });
      } else if (_first == pin) {
        await lock.createPin(pin);
      } else {
        setState(() {
          _first = null;
          _error = t.lockMismatch;
        });
      }
      return;
    }
    final result = await lock.checkPin(pin);
    if (!mounted) return;
    switch (result) {
      case PinResult.ok:
        break;
      case PinResult.wrong:
        final left = maxPinAttempts - ref.read(appLockProvider).failures;
        setState(() => _error = t.lockWrong('$left'));
      case PinResult.tooMany:
        ScaffoldMessenger.maybeOf(context)
            ?.showSnackBar(SnackBar(content: Text(t.lockTooMany)));
        context.go('/');
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final title = widget.create
        ? (_first == null ? t.lockCreateTitle : t.lockConfirmTitle)
        : t.lockTitle;
    return Scaffold(
      key: const Key('lock-screen'),
      appBar: AppBar(title: Text(t.recordTitle)),
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          const Icon(
            Icons.lock_outline,
            size: 56,
            color: SehatiColors.brand600,
          ),
          const SizedBox(height: 16),
          Text(
            title,
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          Text(
            widget.create ? t.lockCreateHint : t.lockHint,
            textAlign: TextAlign.center,
            style: const TextStyle(color: SehatiColors.inkMuted),
          ),
          const SizedBox(height: 24),
          Center(
            child: SizedBox(
              width: 200,
              child: TextField(
                key: const Key('pin-field'),
                controller: _controller,
                autofocus: true,
                obscureText: true,
                keyboardType: TextInputType.number,
                textAlign: TextAlign.center,
                textDirection: TextDirection.ltr,
                maxLength: 4,
                style: const TextStyle(fontSize: 28, letterSpacing: 12),
                inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                onChanged: _entered,
              ),
            ),
          ),
          if (_error != null) ErrorBanner(_error!),
          if (_biometrics) ...[
            const SizedBox(height: 16),
            OutlinedButton.icon(
              key: const Key('pin-fingerprint'),
              onPressed: _useBiometrics,
              icon: const Icon(Icons.fingerprint),
              label: Text(t.lockFingerprint),
            ),
          ],
        ],
      ),
    );
  }
}
