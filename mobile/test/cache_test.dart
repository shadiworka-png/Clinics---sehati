import 'dart:io';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sehati_patient/api/api_error.dart';
import 'package:sehati_patient/app/providers.dart';
import 'package:sehati_patient/cache/cache_store.dart';
import 'package:sehati_patient/cache/cached.dart';

import 'support/app_harness.dart';

void main() {
  group('FileCacheStore', () {
    late Directory dir;
    late FileCacheStore store;

    setUp(() {
      dir = Directory.systemTemp.createTempSync('sehati-cache');
      store = FileCacheStore(maxEntries: 3, directory: () async => dir);
    });
    tearDown(() {
      if (dir.existsSync()) dir.deleteSync(recursive: true);
    });

    test('keeps answers across restarts', () async {
      await store.write('public/doctors/7/', {'id': 7, 'name': 'د. منى'});
      final again = FileCacheStore(directory: () async => dir);
      final entry = await again.read('public/doctors/7/');
      expect(entry?.data, {'id': 7, 'name': 'د. منى'});
      expect(DateTime.now().difference(entry!.savedAt).inMinutes, 0);
    });

    test('a damaged file is a miss, not a crash', () async {
      await store.write('k', [1, 2]);
      for (final f in dir.listSync().whereType<File>()) {
        f.writeAsStringSync('{"key": "k", "da');
      }
      expect(await store.read('k'), isNull);
    });

    test('keeps only the newest entries', () async {
      for (var i = 0; i < 5; i++) {
        await store.write('k$i', i);
        await Future<void>.delayed(const Duration(milliseconds: 20));
      }
      expect(dir.listSync().whereType<File>().length, 3);
      expect(await store.read('k0'), isNull);
      expect((await store.read('k4'))?.data, 4);
    });

    test('clear removes everything', () async {
      await store.write('k', 1);
      await store.clear();
      expect(await store.read('k'), isNull);
    });
  });

  test('apiPath drops empty filters and orders parameters', () {
    expect(apiPath('search/doctors/'), 'search/doctors/');
    expect(
      apiPath('search/doctors/', {
        'q': 'منى',
        'district': null,
        'available_today': '1',
        'specialty': '',
      }),
      'search/doctors/?available_today=1&q=%D9%85%D9%86%D9%89',
    );
  });

  group('CachedJson', () {
    late Harness h;
    late ProviderContainer container;

    setUp(() {
      h = Harness();
      container = ProviderContainer(retry: noAutoRetry, overrides: h.overrides);
      addTearDown(container.dispose);
    });

    Future<Fetched<Object?>> settle(String path) async {
      final sub = container.listen(cachedJsonProvider(path), (_, _) {});
      addTearDown(sub.close);
      await container.read(cachedJsonProvider(path).future);
      await Future<void>.delayed(Duration.zero);
      await Future<void>.delayed(Duration.zero);
      return container.read(cachedJsonProvider(path)).requireValue;
    }

    test('first load goes to the server and fills the cache', () async {
      h.backend.reply('GET specialties/', 200, [
        {'id': 1, 'name': 'الباطنية'},
      ]);
      final value = await settle('specialties/');
      expect(value.fromCache, isFalse);
      expect((await h.cache.read('specialties/'))?.data, [
        {'id': 1, 'name': 'الباطنية'},
      ]);
    });

    test(
      'a cached answer shows at once and is then replaced by the fresh one',
      () async {
        await h.cache.write('specialties/', ['old']);
        h.backend.reply('GET specialties/', 200, ['new']);
        final sub = container.listen(
          cachedJsonProvider('specialties/'),
          (_, _) {},
        );
        addTearDown(sub.close);
        final first = await container.read(
          cachedJsonProvider('specialties/').future,
        );
        expect(first.data, ['old']);
        expect(first.fromCache, isTrue);
        await Future<void>.delayed(const Duration(milliseconds: 10));
        final fresh = container
            .read(cachedJsonProvider('specialties/'))
            .requireValue;
        expect(fresh.data, ['new']);
        expect(fresh.fromCache, isFalse);
      },
    );

    test('offline with a cached copy keeps showing it and says so', () async {
      await h.cache.write('specialties/', ['old']);
      h.backend.offline = true;
      final sub = container.listen(
        cachedJsonProvider('specialties/'),
        (_, _) {},
      );
      addTearDown(sub.close);
      await container.read(cachedJsonProvider('specialties/').future);
      await Future<void>.delayed(const Duration(milliseconds: 10));
      final value = container
          .read(cachedJsonProvider('specialties/'))
          .requireValue;
      expect(value.data, ['old']);
      expect(value.error?.offline, isTrue);
    });

    test(
      'offline with nothing cached is an error the screen can retry',
      () async {
        h.backend.offline = true;
        final sub = container.listen(
          cachedJsonProvider('specialties/'),
          (_, _) {},
        );
        addTearDown(sub.close);
        await expectLater(
          container.read(cachedJsonProvider('specialties/').future),
          throwsA(isA<ApiError>().having((e) => e.offline, 'offline', true)),
        );
      },
    );
  });
}
