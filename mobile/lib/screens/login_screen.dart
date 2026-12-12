import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../account/legal.dart';
import '../app/providers.dart';
import '../app/theme.dart';
import '../auth/auth_controller.dart';
import '../auth/phone.dart';
import '../l10n/gen/app_localizations.dart';
import '../widgets/error_banner.dart';

enum _Step { phone, code, name, staff }

class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key, this.next});

  /// Where to go after signing in (an in-app path only).
  final String? next;

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  static const resendSeconds = 60;

  final _phone = TextEditingController();
  final _code = TextEditingController();
  final _name = TextEditingController();
  _Step _step = _Step.phone;
  String _local = '';
  String? _error;
  String? _info;
  bool _busy = false;
  int _wait = 0;
  Timer? _timer;

  @override
  void dispose() {
    _timer?.cancel();
    _phone.dispose();
    _code.dispose();
    _name.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    setState(() {
      _busy = true;
      _error = null;
      _info = null;
    });
    try {
      await action();
    } catch (e) {
      if (mounted) setState(() => _error = errorText(context, e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _startTimer() {
    _timer?.cancel();
    setState(() => _wait = resendSeconds);
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted || _wait <= 1) timer.cancel();
      if (mounted) setState(() => _wait = _wait > 0 ? _wait - 1 : 0);
    });
  }

  Future<void> _sendCode({bool again = false}) async {
    final t = AppLocalizations.of(context);
    final local = normalizeYemeniMobile(_phone.text);
    if (local == null) {
      setState(() => _error = t.phoneInvalid);
      return;
    }
    await _run(() async {
      await ref.read(authProvider.notifier).requestCode(local);
      _local = local;
      _code.clear();
      _startTimer();
      setState(() {
        _step = _Step.code;
        if (again) _info = t.codeResent;
      });
    });
  }

  Future<void> _verify() => _run(() async {
    final outcome = await ref
        .read(authProvider.notifier)
        .verify(phone: _local, code: _code.text);
    switch (outcome) {
      case VerifyOutcome.staffAccount:
        setState(() => _step = _Step.staff);
      case VerifyOutcome.newAccount:
        setState(() => _step = _Step.name);
      case VerifyOutcome.signedIn:
        _done();
    }
  });

  Future<void> _saveName() async {
    final t = AppLocalizations.of(context);
    if (_name.text.trim().length < 3) {
      setState(() => _error = t.nameRequired);
      return;
    }
    await _run(() async {
      await ref.read(authProvider.notifier).updateName(_name.text);
      _done();
    });
  }

  /// Back to where sign-in was asked for (e.g. the doctor page), or to [LoginScreen.next].
  void _done() {
    final next = widget.next;
    final safe = next != null && next.startsWith('/') && !next.startsWith('//');
    if (context.canPop()) {
      context.pop();
    } else {
      context.go(safe ? next : '/');
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final title = switch (_step) {
      _Step.name => t.nameTitle,
      _Step.staff => t.staffAccountTitle,
      _ => t.loginTitle,
    };
    return Scaffold(
      appBar: AppBar(title: Text(t.loginButton)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Text(
              title,
              style: Theme.of(context).textTheme.headlineSmall
                  ?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 16),
            if (_error != null) ...[
              ErrorBanner(_error!),
              const SizedBox(height: 12),
            ],
            if (_info != null) ...[
              Text(_info!, style: const TextStyle(color: SehatiColors.ok)),
              const SizedBox(height: 12),
            ],
            ...switch (_step) {
              _Step.phone => _phoneStep(t),
              _Step.code => _codeStep(t),
              _Step.name => _nameStep(t),
              _Step.staff => _staffStep(t),
            },
          ],
        ),
      ),
    );
  }

  List<Widget> _phoneStep(AppLocalizations t) => [
    Text(t.loginIntro, style: const TextStyle(color: SehatiColors.inkMuted)),
    const SizedBox(height: 16),
    TextField(
      key: const Key('phone'),
      controller: _phone,
      keyboardType: TextInputType.phone,
      textDirection: TextDirection.ltr,
      autofillHints: const [AutofillHints.telephoneNumberNational],
      inputFormatters: [LengthLimitingTextInputFormatter(16)],
      decoration: InputDecoration(
        labelText: t.phoneLabel,
        hintText: t.phoneHint,
        prefixIcon: const Icon(Icons.phone_iphone),
      ),
      onSubmitted: (_) => _sendCode(),
    ),
    const SizedBox(height: 20),
    FilledButton(
      key: const Key('send-code'),
      onPressed: _busy ? null : _sendCode,
      child: Text(t.sendCode),
    ),
  ];

  List<Widget> _codeStep(AppLocalizations t) => [
    Text(
      t.codeHint(_local),
      style: const TextStyle(color: SehatiColors.inkMuted),
    ),
    const SizedBox(height: 16),
    TextField(
      key: const Key('code'),
      controller: _code,
      keyboardType: TextInputType.number,
      textDirection: TextDirection.ltr,
      textAlign: TextAlign.center,
      autofillHints: const [AutofillHints.oneTimeCode],
      inputFormatters: [
        FilteringTextInputFormatter.digitsOnly,
        LengthLimitingTextInputFormatter(6),
      ],
      style: const TextStyle(fontSize: 24, letterSpacing: 8),
      decoration: InputDecoration(labelText: t.codeLabel),
      onChanged: (value) {
        setState(() {});
        if (value.length == 6 && !_busy) _verify();
      },
    ),
    const SizedBox(height: 20),
    FilledButton(
      key: const Key('verify'),
      onPressed: _busy || _code.text.length != 6 ? null : _verify,
      child: Text(t.verify),
    ),
    const SizedBox(height: 8),
    const LegalLinks(),
    Wrap(
      alignment: WrapAlignment.spaceBetween,
      children: [
        TextButton(
          onPressed: _busy ? null : () => setState(() => _step = _Step.phone),
          child: Text(t.changePhone),
        ),
        TextButton(
          onPressed: _busy || _wait > 0 ? null : () => _sendCode(again: true),
          child: Text(_wait > 0 ? t.resendIn(_wait) : t.resend),
        ),
      ],
    ),
  ];

  List<Widget> _nameStep(AppLocalizations t) => [
    Text(t.nameIntro, style: const TextStyle(color: SehatiColors.inkMuted)),
    const SizedBox(height: 16),
    TextField(
      key: const Key('name'),
      controller: _name,
      textCapitalization: TextCapitalization.words,
      autofillHints: const [AutofillHints.name],
      decoration: InputDecoration(labelText: t.nameLabel),
      onSubmitted: (_) => _saveName(),
    ),
    const SizedBox(height: 20),
    FilledButton(
      key: const Key('save-name'),
      onPressed: _busy ? null : _saveName,
      child: Text(t.continueButton),
    ),
  ];

  List<Widget> _staffStep(AppLocalizations t) => [
    Text(t.staffAccountBody),
    const SizedBox(height: 20),
    OutlinedButton(
      onPressed: () => setState(() {
        _step = _Step.phone;
        _code.clear();
      }),
      child: Text(t.backButton),
    ),
  ];
}
