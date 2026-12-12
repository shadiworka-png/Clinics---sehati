import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../account/legal.dart';
import '../account/update_gate.dart';
import '../booking/booking_service.dart';
import '../cache/cached.dart';
import '../l10n/gen/app_localizations.dart';
import '../live/live_position.dart';
import '../push/push_client.dart';
import '../billing/billing_service.dart';
import '../record/record_service.dart';
import '../push/push_controller.dart';
import 'router.dart';
import 'theme.dart';

/// The app is Arabic only (SPEC: no non-Arabic patient UI), so the locale is fixed.
const appLocale = Locale('ar');

final scaffoldMessengerKey = GlobalKey<ScaffoldMessengerState>();

class SehatiApp extends ConsumerStatefulWidget {
  const SehatiApp({super.key});

  @override
  ConsumerState<SehatiApp> createState() => _SehatiAppState();
}

class _SehatiAppState extends ConsumerState<SehatiApp> {
  final _subscriptions = <StreamSubscription<PushMessage>>[];

  @override
  void initState() {
    super.initState();
    final push = ref.read(pushClientProvider);
    _subscriptions
      ..add(push.onForeground.listen(_onForeground))
      ..add(push.onOpened.listen(_open));
    unawaited(push.initialMessage().then((m) => m == null ? null : _open(m)));
  }

  @override
  void dispose() {
    for (final s in _subscriptions) {
      unawaited(s.cancel());
    }
    super.dispose();
  }

  /// Consent requests open the requests tab; emergency access opens the access log.
  int? _recordTab(PushMessage message) => switch (message.kind) {
    'consent_request' => 2,
    'emergency_access' => 3,
    'lab_order' || 'lab_ready' => 4,
    'prescription' => 5,
    _ => null,
  };

  /// Tapping a notification opens that appointment's live page.
  void _open(PushMessage message) {
    if (message.kind == 'invoice' && mounted) {
      unawaited(ref.read(routerProvider).push('/account/invoices'));
      return;
    }
    final record = _recordTab(message);
    if (record != null && mounted) {
      unawaited(ref.read(routerProvider).push('/record?tab=$record'));
      return;
    }
    final id = message.appointmentId;
    if (id != null && mounted) {
      unawaited(ref.read(routerProvider).push('/appointments/$id'));
    }
  }

  /// Android does not show notifications while the app is open, so show it in the app and
  /// refresh what it is about.
  void _onForeground(PushMessage message) {
    if (message.kind == 'invoice') ref.invalidate(myInvoicesProvider);
    final record = _recordTab(message);
    if (record != null) {
      ref
        ..invalidate(consentRequestsProvider)
        ..invalidate(accessLogProvider);
    }
    final id = message.appointmentId;
    if (id != null) {
      ref.invalidate(livePositionProvider(id));
      ref.invalidate(cachedJsonProvider('appointments/$id/'));
      ref.invalidate(cachedJsonProvider(upcomingPath));
    }
    final text = message.body ?? message.title;
    if (text == null) return;
    scaffoldMessengerKey.currentState?.showSnackBar(
      SnackBar(
        key: const Key('push-banner'),
        content: Text(text),
        duration: const Duration(seconds: 8),
        // A snackbar with an action stays open by default, which would block
        // every later message in the app.
        persist: false,
        action: record != null
            ? SnackBarAction(
                key: const Key('push-open-record'),
                label: lookupAppLocalizations(appLocale).openRecord,
                onPressed: () => _open(message),
              )
            : id == null
            ? null
            : SnackBarAction(
                label: lookupAppLocalizations(appLocale).followTurn,
                onPressed: () => _open(message),
              ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      onGenerateTitle: (context) => AppLocalizations.of(context).appName,
      debugShowCheckedModeBanner: false,
      scaffoldMessengerKey: scaffoldMessengerKey,
      theme: buildTheme(),
      locale: appLocale,
      supportedLocales: const [appLocale],
      localizationsDelegates: const [
        AppLocalizations.delegate,
        ...GlobalMaterialLocalizations.delegates,
      ],
      routerConfig: ref.watch(routerProvider),
      builder: (context, child) =>
          UpdateGate(child: TermsGate(child: child ?? const SizedBox.shrink())),
    );
  }
}
