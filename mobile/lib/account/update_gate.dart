import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../app/config.dart';
import '../app/theme.dart';
import '../app/version.dart';
import '../cache/cached.dart';
import '../l10n/gen/app_localizations.dart';

/// What the server says about app versions (public, cached on the phone).
class AppVersionInfo {
  const AppVersionInfo({
    this.minVersion = '',
    this.latestVersion = '',
    this.downloadUrl = '',
    this.supportPhone = '',
  });

  factory AppVersionInfo.fromJson(Object? json) {
    if (json is! Map) return const AppVersionInfo();
    String text(String key) => (json[key] as String?) ?? '';
    return AppVersionInfo(
      minVersion: text('min_version'),
      latestVersion: text('latest_version'),
      downloadUrl: text('download_url'),
      supportPhone: text('support_phone'),
    );
  }

  final String minVersion;
  final String latestVersion;
  final String downloadUrl;
  final String supportPhone;

  bool get updateRequired => isBelow(appVersion, minVersion);
  bool get updateAvailable => isBelow(appVersion, latestVersion);
}

const appConfigPath = 'app/config/';

/// The last known version info; empty while unknown (e.g. first start offline).
final appVersionInfoProvider = Provider.autoDispose<AppVersionInfo>((ref) {
  final data = ref.watch(cachedJsonProvider(appConfigPath)).value?.data;
  return AppVersionInfo.fromJson(data);
});

/// Replaces the whole app with an update screen when this version is no longer
/// supported. The check uses the cached answer too, so it also applies offline.
class UpdateGate extends ConsumerWidget {
  const UpdateGate({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final info = ref.watch(appVersionInfoProvider);
    if (!info.updateRequired) return child;
    return UpdateRequiredScreen(info: info);
  }
}

class UpdateRequiredScreen extends StatelessWidget {
  const UpdateRequiredScreen({super.key, required this.info});

  final AppVersionInfo info;

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
      key: const Key('update-required'),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Icon(
                Icons.system_update,
                size: 64,
                color: SehatiColors.brand600,
              ),
              const SizedBox(height: 16),
              Text(
                t.updateTitle,
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.headlineSmall
                    ?.copyWith(fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 8),
              Text(t.updateBody, textAlign: TextAlign.center),
              const SizedBox(height: 24),
              if (info.downloadUrl.isNotEmpty)
                FilledButton.icon(
                  key: const Key('update-button'),
                  onPressed: () => openLink(info.downloadUrl),
                  icon: const Icon(Icons.download),
                  label: Text(t.updateButton),
                ),
              if (info.supportPhone.isNotEmpty) ...[
                const SizedBox(height: 16),
                Text(
                  t.supportPhone(info.supportPhone),
                  textAlign: TextAlign.center,
                  textDirection: TextDirection.rtl,
                ),
              ],
              const SizedBox(height: 16),
              Text(
                t.appVersion(appVersion),
                textAlign: TextAlign.center,
                style: const TextStyle(color: SehatiColors.inkMuted),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Opens an https link (download page) or a `tel:` number outside the app.
/// Other schemes are refused, so a changed server value cannot open anything else.
Future<bool> openLink(String link) async {
  final uri = Uri.tryParse(link);
  if (uri == null || !const {'https', 'tel'}.contains(uri.scheme)) {
    return false;
  }
  return launchUrl(uri, mode: LaunchMode.externalApplication);
}
