import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../app/providers.dart';
import '../app/theme.dart';
import '../auth/auth_controller.dart';
import '../l10n/gen/app_localizations.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final auth = ref.watch(authProvider);
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            const Icon(Icons.favorite_border, color: SehatiColors.brand600),
            const SizedBox(width: 8),
            Text(
              t.appName,
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
          ],
        ),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(
            auth is SignedIn && auth.me.fullName.isNotEmpty
                ? t.homeGreeting(auth.me.fullName)
                : t.homeTitle,
            style: Theme.of(context).textTheme.headlineSmall
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          Text(
            t.homeBody,
            style: const TextStyle(color: SehatiColors.inkMuted),
          ),
          const SizedBox(height: 24),
          switch (auth) {
            AuthLoading() => const Center(child: CircularProgressIndicator()),
            SignedOut() => FilledButton.icon(
              key: const Key('login'),
              onPressed: () => context.push('/login'),
              icon: const Icon(Icons.login),
              label: Text(t.loginButton),
            ),
            SignedIn() => OutlinedButton.icon(
              key: const Key('logout'),
              onPressed: () => ref.read(authProvider.notifier).logout(),
              icon: const Icon(Icons.logout),
              label: Text(t.logoutButton),
            ),
          },
        ],
      ),
    );
  }
}
