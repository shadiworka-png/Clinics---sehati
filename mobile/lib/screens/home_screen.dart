import 'package:material_ui/material_ui.dart';

import '../app/theme.dart';
import '../l10n/gen/app_localizations.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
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
            t.homeTitle,
            style: Theme.of(context).textTheme.headlineSmall
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          Text(
            t.homeBody,
            style: const TextStyle(color: SehatiColors.inkMuted),
          ),
        ],
      ),
    );
  }
}
