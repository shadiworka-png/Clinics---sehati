import 'package:flutter/services.dart' show appFlavor;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'app/app.dart';
import 'app/providers.dart';
import 'push/hms_push_client.dart';
import 'push/push_client.dart';
import 'push/push_controller.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // The AppGallery build (flavor "huawei") runs on Huawei phones without Google services.
  final push = appFlavor == 'huawei'
      ? await HmsPushClient.start()
      : await FirebasePushClient.start();
  runApp(
    ProviderScope(
      retry: noAutoRetry,
      overrides: [pushClientProvider.overrideWithValue(push)],
      child: const SehatiApp(),
    ),
  );
}
