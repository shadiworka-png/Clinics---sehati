import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../account/account_service.dart';
import '../api/api_error.dart';
import '../account/update_gate.dart';
import '../app/config.dart';
import '../app/providers.dart';
import '../app/theme.dart';
import '../auth/auth_controller.dart';
import '../l10n/gen/app_localizations.dart';
import '../push/push_controller.dart';
import '../widgets/error_banner.dart';

/// "حسابي" tab: profile, family, notifications, logout and app version.
class AccountScreen extends ConsumerWidget {
  const AccountScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final auth = ref.watch(authProvider);
    final profile = ref.watch(myProfileProvider);
    final info = ref.watch(appVersionInfoProvider);
    final pushAvailable = ref.watch(pushClientProvider).available;
    final me = auth is SignedIn ? auth.me : null;
    return Scaffold(
      appBar: AppBar(title: Text(t.accountTitle)),
      body: ListView(
        padding: const EdgeInsets.symmetric(vertical: 8),
        children: [
          if (me != null)
            ListTile(
              leading: const CircleAvatar(child: Icon(Icons.person)),
              title: Text(
                me.fullName,
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              subtitle: Text(
                me.phone,
                textDirection: TextDirection.ltr,
                textAlign: TextAlign.end,
              ),
            ),
          const Divider(),
          ListTile(
            key: const Key('open-profile'),
            leading: const Icon(Icons.badge_outlined),
            title: Text(t.myProfile),
            subtitle: profile.hasValue && profile.value == null
                ? Text(
                    t.profileMissing,
                    style: const TextStyle(color: SehatiColors.danger),
                  )
                : Text(t.myProfileHint),
            trailing: const Icon(Icons.chevron_left),
            onTap: () => context.push('/account/profile'),
          ),
          ListTile(
            key: const Key('open-record'),
            leading: const Icon(Icons.favorite_outline),
            title: Text(t.recordTitle),
            subtitle: Text(t.recordHint),
            trailing: const Icon(Icons.chevron_left),
            onTap: () => context.push('/record'),
          ),
          ListTile(
            key: const Key('open-invoices'),
            leading: const Icon(Icons.receipt_long_outlined),
            title: Text(t.invoicesTitle),
            subtitle: Text(t.invoicesHint),
            trailing: const Icon(Icons.chevron_left),
            onTap: () => context.push('/account/invoices'),
          ),
          ListTile(
            key: const Key('open-family'),
            leading: const Icon(Icons.family_restroom),
            title: Text(t.familyTitle),
            subtitle: Text(t.familyHint),
            trailing: const Icon(Icons.chevron_left),
            onTap: () => context.push('/account/family'),
          ),
          const Divider(),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
            child: Text(
              t.settingsTitle,
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
          ),
          if (pushAvailable)
            SwitchListTile(
              key: const Key('notifications-switch'),
              secondary: const Icon(Icons.notifications_outlined),
              title: Text(t.notificationsSwitch),
              subtitle: Text(t.notificationsHint),
              value: ref.watch(pushEnabledProvider),
              onChanged: (v) => ref.read(pushEnabledProvider.notifier).set(v),
            ),
          if (info.updateAvailable && info.downloadUrl.isNotEmpty)
            ListTile(
              key: const Key('update-available'),
              leading: const Icon(Icons.system_update),
              title: Text(t.updateAvailable),
              trailing: TextButton(
                onPressed: () => openLink(info.downloadUrl),
                child: Text(t.updateButton),
              ),
            ),
          if (info.supportPhone.isNotEmpty)
            ListTile(
              leading: const Icon(Icons.support_agent),
              title: Text(t.supportPhone(info.supportPhone)),
              onTap: () => openLink('tel:${info.supportPhone}'),
            ),
          Padding(
            padding: const EdgeInsets.all(16),
            child: OutlinedButton.icon(
              key: const Key('logout'),
              onPressed: () async {
                await ref.read(authProvider.notifier).logout();
                if (context.mounted) context.go('/');
              },
              icon: const Icon(Icons.logout),
              label: Text(t.logoutButton),
            ),
          ),
          ListTile(
            key: const Key('delete-account'),
            leading: const Icon(
              Icons.person_remove_outlined,
              color: SehatiColors.danger,
            ),
            title: Text(
              t.deleteAccount,
              style: const TextStyle(color: SehatiColors.danger),
            ),
            subtitle: Text(t.deleteAccountHint),
            onTap: () => _deleteAccount(context, ref),
          ),
          Text(
            t.appVersion(appVersion),
            key: const Key('app-version'),
            textAlign: TextAlign.center,
            style: const TextStyle(color: SehatiColors.inkMuted),
          ),
          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              TextButton(
                key: const Key('account-terms'),
                onPressed: () => context.push('/legal/terms'),
                child: Text(t.legalTerms),
              ),
              TextButton(
                key: const Key('account-privacy'),
                onPressed: () => context.push('/legal/privacy'),
                child: Text(t.legalPrivacy),
              ),
            ],
          ),
          const SizedBox(height: 16),
        ],
      ),
    );
  }

  Future<void> _deleteAccount(BuildContext context, WidgetRef ref) async {
    final t = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final sure = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(t.deleteAccount),
        content: Text(t.deleteAccountConfirm),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(t.deleteAccountNo),
          ),
          TextButton(
            key: const Key('delete-account-yes'),
            onPressed: () => Navigator.pop(context, true),
            child: Text(
              t.deleteAccountYes,
              style: const TextStyle(color: SehatiColors.danger),
            ),
          ),
        ],
      ),
    );
    if (sure != true) return;
    try {
      await ref.read(accountServiceProvider).requestDeletion();
      messenger.showSnackBar(SnackBar(content: Text(t.deleteAccountDone)));
      if (context.mounted) context.go('/');
    } on ApiError catch (e) {
      if (context.mounted) {
        messenger.showSnackBar(SnackBar(content: Text(errorText(context, e))));
      }
    }
  }
}
