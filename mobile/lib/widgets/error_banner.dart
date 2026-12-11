import 'package:material_ui/material_ui.dart';

import '../api/api_error.dart';
import '../app/theme.dart';
import '../l10n/gen/app_localizations.dart';

/// Arabic text for any error: the server's own message when it sent one.
String errorText(BuildContext context, Object error) {
  final t = AppLocalizations.of(context);
  final api = ApiError.from(error);
  if (api.offline) return t.errorOffline;
  return api.message ?? t.errorGeneric;
}

class ErrorBanner extends StatelessWidget {
  const ErrorBanner(this.message, {super.key});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      liveRegion: true,
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: const Color(0xFFFEF2F2),
          border: Border.all(color: const Color(0xFFFECACA)),
          borderRadius: BorderRadius.circular(12),
        ),
        child: Row(
          children: [
            const Icon(Icons.error_outline, color: SehatiColors.danger),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                message,
                style: const TextStyle(color: SehatiColors.danger),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
