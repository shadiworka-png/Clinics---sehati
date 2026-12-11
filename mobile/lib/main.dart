import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'app/app.dart';
import 'app/providers.dart';
import 'push/push_client.dart';
import 'push/push_controller.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final push = await FirebasePushClient.start();
  runApp(
    ProviderScope(
      retry: noAutoRetry,
      overrides: [pushClientProvider.overrideWithValue(push)],
      child: const SehatiApp(),
    ),
  );
}
