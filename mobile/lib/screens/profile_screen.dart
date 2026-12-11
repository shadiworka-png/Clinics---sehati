import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../account/account_service.dart';
import '../account/patient_form.dart';
import '../l10n/gen/app_localizations.dart';
import '../widgets/error_banner.dart';

/// The account holder's own patient profile (needed before booking).
class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final profile = ref.watch(myProfileProvider);
    return Scaffold(
      appBar: AppBar(title: Text(t.myProfile)),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          switch (profile) {
            AsyncData(:final value) => Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (value == null) ...[
                  Text(t.profileMissing),
                  const SizedBox(height: 12),
                ],
                PatientForm(
                  initial: value,
                  onSave: (input) async {
                    await ref.read(accountServiceProvider).saveProfile(input);
                    if (!context.mounted) return;
                    savedAndBack(context, t);
                  },
                ),
              ],
            ),
            AsyncError(:final error) => Column(
              children: [
                ErrorBanner(errorText(context, error)),
                TextButton(
                  onPressed: () => ref.invalidate(myProfileProvider),
                  child: Text(t.retry),
                ),
              ],
            ),
            _ => const Center(child: CircularProgressIndicator()),
          },
        ],
      ),
    );
  }
}

/// Confirms a save and returns to the page that opened the form.
void savedAndBack(BuildContext context, AppLocalizations t) {
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(t.saved)));
  if (context.canPop()) context.pop();
}
