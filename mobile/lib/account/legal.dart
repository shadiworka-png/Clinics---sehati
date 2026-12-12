import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../app/providers.dart';
import '../app/theme.dart';
import '../auth/auth_controller.dart';
import '../cache/cached.dart';
import '../l10n/gen/app_localizations.dart';

class LegalSection {
  const LegalSection(this.heading, this.body);
  final String heading;
  final List<String> body;
}

class LegalDoc {
  const LegalDoc(this.title, this.sections);

  factory LegalDoc.fromJson(Object? json) {
    if (json is! Map) return const LegalDoc('', []);
    final sections = (json['sections'] as List? ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(
          (s) => LegalSection((s['heading'] as String?) ?? '', [
            for (final p in (s['body'] as List? ?? const [])) '$p',
          ]),
        )
        .toList();
    return LegalDoc((json['title'] as String?) ?? '', sections);
  }

  final String title;
  final List<LegalSection> sections;
}

/// Terms of use, privacy policy and record-sharing texts from `legal/`.
class Legal {
  const Legal({
    required this.version,
    required this.draft,
    required this.terms,
    required this.privacy,
    required this.recordConsent,
  });

  static Legal? fromJson(Object? json) {
    if (json is! Map || json['terms'] == null) return null;
    return Legal(
      version: (json['terms_version'] as String?) ?? '',
      draft: json['draft'] == true,
      terms: LegalDoc.fromJson(json['terms']),
      privacy: LegalDoc.fromJson(json['privacy']),
      recordConsent: LegalDoc.fromJson(json['record_consent']),
    );
  }

  final String version;
  final bool draft;
  final LegalDoc terms;
  final LegalDoc privacy;
  final LegalDoc recordConsent;

  LegalDoc doc(String name) => name == 'privacy' ? privacy : terms;
}

const legalPath = 'legal/';

/// Cached on the phone, so the texts are readable offline once seen.
final legalProvider = Provider.autoDispose<AsyncValue<Legal?>>((ref) {
  return ref
      .watch(cachedJsonProvider(legalPath))
      .whenData((fetched) => Legal.fromJson(fetched.data));
});

class LegalText extends StatelessWidget {
  const LegalText({super.key, required this.doc});
  final LegalDoc doc;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      for (final section in doc.sections) ...[
        const SizedBox(height: 12),
        Text(
          section.heading,
          style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
        ),
        for (final paragraph in section.body)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Text(paragraph, style: const TextStyle(height: 1.5)),
          ),
      ],
    ],
  );
}

Widget _loadingOr(BuildContext context, AsyncValue<Legal?> legal) {
  final t = AppLocalizations.of(context);
  return legal.isLoading
      ? const Center(child: CircularProgressIndicator())
      : Text(t.legalUnavailable);
}

/// `/legal/terms` and `/legal/privacy`.
class LegalScreen extends ConsumerWidget {
  const LegalScreen({super.key, required this.name});
  final String name;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final legal = ref.watch(legalProvider);
    final value = legal.value;
    return Scaffold(
      appBar: AppBar(
        title: Text(name == 'privacy' ? t.legalPrivacy : t.legalTerms),
      ),
      body: ListView(
        key: Key('legal-$name'),
        padding: const EdgeInsets.all(16),
        children: [
          if (value == null)
            _loadingOr(context, legal)
          else ...[
            if (value.draft)
              Text(
                t.legalDraft,
                style: const TextStyle(color: SehatiColors.inkMuted),
              ),
            LegalText(doc: value.doc(name)),
          ],
        ],
      ),
    );
  }
}

/// Links to the two texts, used on the sign-in screen and in the gate.
class LegalLinks extends StatelessWidget {
  const LegalLinks({super.key, this.onOpen});

  /// Opens a text; defaults to the `/legal/...` page.
  final void Function(String name)? onOpen;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    void open(String name) =>
        onOpen != null ? onOpen!(name) : context.push('/legal/$name');
    return Wrap(
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        Text(
          t.legalAgreePrefix,
          style: const TextStyle(color: SehatiColors.inkMuted),
        ),
        TextButton(
          key: const Key('open-terms'),
          onPressed: () => open('terms'),
          child: Text(t.legalTerms),
        ),
        TextButton(
          key: const Key('open-privacy'),
          onPressed: () => open('privacy'),
          child: Text(t.legalPrivacy),
        ),
      ],
    );
  }
}

/// After a new version of the terms is published, the whole app waits for the user
/// to accept it. (New users accept on the sign-in screen.)
class TermsGate extends ConsumerStatefulWidget {
  const TermsGate({super.key, required this.child});
  final Widget child;

  @override
  ConsumerState<TermsGate> createState() => _TermsGateState();
}

class _TermsGateState extends ConsumerState<TermsGate> {
  bool _busy = false;
  String? _open;

  Future<void> _accept() async {
    setState(() => _busy = true);
    try {
      await ref.read(authProvider.notifier).acceptTerms();
    } on Exception {
      // Stays on the gate; the button can be pressed again.
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authProvider);
    if (auth is! SignedIn || auth.me.termsCurrent) return widget.child;
    final t = AppLocalizations.of(context);
    final legal = ref.watch(legalProvider);
    final value = legal.value;
    return Scaffold(
      key: const Key('terms-gate'),
      appBar: AppBar(title: Text(t.legalGateTitle)),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(t.legalGateBody),
          LegalLinks(onOpen: (name) => setState(() => _open = name)),
          if (_open != null)
            value == null
                ? _loadingOr(context, legal)
                : LegalText(doc: value.doc(_open!)),
          const SizedBox(height: 16),
          FilledButton(
            key: const Key('accept-terms'),
            onPressed: _busy ? null : _accept,
            child: Text(t.legalAccept),
          ),
        ],
      ),
    );
  }
}

/// Before the patient first opens the medical record: who can see it, in plain words.
class RecordConsentGate extends ConsumerStatefulWidget {
  const RecordConsentGate({super.key, required this.child});
  final Widget child;

  @override
  ConsumerState<RecordConsentGate> createState() => _RecordConsentGateState();
}

class _RecordConsentGateState extends ConsumerState<RecordConsentGate> {
  bool _busy = false;

  Future<void> _accept() async {
    setState(() => _busy = true);
    try {
      await ref.read(authProvider.notifier).acceptRecordConsent();
    } on Exception {
      // Stays here; the button can be pressed again.
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authProvider);
    if (auth is! SignedIn || auth.me.recordConsentCurrent) return widget.child;
    final t = AppLocalizations.of(context);
    final legal = ref.watch(legalProvider);
    final value = legal.value;
    return Scaffold(
      key: const Key('record-consent'),
      appBar: AppBar(title: Text(t.recordTitle)),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (value == null)
            _loadingOr(context, legal)
          else
            LegalText(doc: value.recordConsent),
          const SizedBox(height: 16),
          FilledButton(
            key: const Key('accept-record-consent'),
            onPressed: _busy || value == null ? null : _accept,
            child: Text(t.legalConsentAccept),
          ),
        ],
      ),
    );
  }
}
