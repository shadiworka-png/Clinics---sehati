import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../api/api_error.dart';
import '../app/providers.dart';
import '../app/theme.dart';
import '../cache/cached.dart';
import '../l10n/gen/app_localizations.dart';
import '../models/directory.dart';
import '../widgets/cached_view.dart';
import '../widgets/doctor_tile.dart';
import '../widgets/error_banner.dart';

class SearchScreen extends ConsumerStatefulWidget {
  const SearchScreen({
    super.key,
    this.initialQuery = '',
    this.initialSpecialty,
  });

  final String initialQuery;
  final int? initialSpecialty;

  @override
  ConsumerState<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends ConsumerState<SearchScreen> {
  late final _query = TextEditingController(text: widget.initialQuery);
  Timer? _debounce;
  bool _clinics = false;
  late int? _specialty = widget.initialSpecialty;
  int? _district;
  bool _today = false;
  late String _q = widget.initialQuery;

  @override
  void dispose() {
    _debounce?.cancel();
    _query.dispose();
    super.dispose();
  }

  void _onQuery(String value) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 450), () {
      if (mounted) setState(() => _q = value.trim());
    });
  }

  String get _path => _clinics
      ? apiPath('search/facilities/', {
          'q': _q,
          'district': _district?.toString(),
        })
      : apiPath('search/doctors/', {
          'q': _q,
          'specialty': _specialty?.toString(),
          'district': _district?.toString(),
          'available_today': _today ? '1' : null,
        });

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    return Scaffold(
      appBar: AppBar(title: Text(t.searchTitle)),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
            child: TextField(
              key: const Key('search-field'),
              controller: _query,
              textInputAction: TextInputAction.search,
              decoration: InputDecoration(
                hintText: t.searchHint,
                prefixIcon: const Icon(Icons.search),
                isDense: true,
              ),
              onChanged: _onQuery,
              onSubmitted: (value) => setState(() => _q = value.trim()),
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: SegmentedButton<bool>(
              segments: [
                ButtonSegment(value: false, label: Text(t.searchTabDoctors)),
                ButtonSegment(value: true, label: Text(t.searchTabClinics)),
              ],
              selected: {_clinics},
              onSelectionChanged: (value) =>
                  setState(() => _clinics = value.first),
            ),
          ),
          _Filters(
            clinics: _clinics,
            specialty: _specialty,
            district: _district,
            today: _today,
            onSpecialty: (v) => setState(() => _specialty = v),
            onDistrict: (v) => setState(() => _district = v),
            onToday: (v) => setState(() => _today = v),
          ),
          Expanded(
            child: CachedView(
              key: ValueKey(_path),
              path: _path,
              builder: (context, data) => _Results(
                path: _path,
                first: data! as Map<String, dynamic>,
                clinics: _clinics,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Filters extends ConsumerWidget {
  const _Filters({
    required this.clinics,
    required this.specialty,
    required this.district,
    required this.today,
    required this.onSpecialty,
    required this.onDistrict,
    required this.onToday,
  });

  final bool clinics;
  final int? specialty;
  final int? district;
  final bool today;
  final ValueChanged<int?> onSpecialty;
  final ValueChanged<int?> onDistrict;
  final ValueChanged<bool> onToday;

  List<Named> _names(AsyncValue<Fetched<Object?>> value) {
    final data = value.value?.data;
    if (data is! List) return const [];
    return data.cast<Map<String, dynamic>>().map(Named.fromJson).toList();
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final t = AppLocalizations.of(context);
    final specialties = _names(ref.watch(cachedJsonProvider('specialties/')));
    final districts = _names(ref.watch(cachedJsonProvider('districts/')));
    Widget picker(
      String label,
      int? value,
      List<Named> items,
      ValueChanged<int?> onChanged,
    ) {
      return DropdownButtonFormField<int?>(
        initialValue: items.any((i) => i.id == value) ? value : null,
        isExpanded: true,
        decoration: InputDecoration(labelText: label, isDense: true),
        items: [
          DropdownMenuItem(value: null, child: Text(t.all)),
          for (final item in items)
            DropdownMenuItem(
              value: item.id,
              child: Text(item.name, overflow: TextOverflow.ellipsis),
            ),
        ],
        onChanged: onChanged,
      );
    }

    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
      child: Column(
        children: [
          Row(
            children: [
              if (!clinics) ...[
                Expanded(
                  child: picker(
                    t.specialty,
                    specialty,
                    specialties,
                    onSpecialty,
                  ),
                ),
                const SizedBox(width: 8),
              ],
              Expanded(
                child: picker(t.district, district, districts, onDistrict),
              ),
            ],
          ),
          if (!clinics)
            SwitchListTile(
              key: const Key('available-today'),
              contentPadding: EdgeInsets.zero,
              dense: true,
              title: Text(t.availableToday),
              value: today,
              onChanged: onToday,
            ),
        ],
      ),
    );
  }
}

/// First page from the cache/server; further pages are fetched on demand.
class _Results extends ConsumerStatefulWidget {
  const _Results({
    required this.path,
    required this.first,
    required this.clinics,
  });

  final String path;
  final Map<String, dynamic> first;
  final bool clinics;

  @override
  ConsumerState<_Results> createState() => _ResultsState();
}

class _ResultsState extends ConsumerState<_Results> {
  final List<Map<String, dynamic>> _more = [];
  int _page = 1;
  bool _hasMore = false;
  bool _loading = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _hasMore = widget.first['next'] != null;
  }

  @override
  void didUpdateWidget(covariant _Results old) {
    super.didUpdateWidget(old);
    if (old.first != widget.first) {
      _more.clear();
      _page = 1;
      _hasMore = widget.first['next'] != null;
    }
  }

  Future<void> _loadMore() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final separator = widget.path.contains('?') ? '&' : '?';
      final data = await ref
          .read(apiClientProvider)
          .getJson('${widget.path}${separator}page=${_page + 1}');
      setState(() {
        _page++;
        _more.addAll((data['results'] as List).cast<Map<String, dynamic>>());
        _hasMore = data['next'] != null;
      });
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = errorText(context, e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final rows = [
      ...(widget.first['results'] as List).cast<Map<String, dynamic>>(),
      ..._more,
    ];
    final count = widget.first['count'] as int;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 4, 16, 24),
      children: [
        Text(
          t.resultsCount(count),
          style: const TextStyle(color: SehatiColors.inkMuted),
        ),
        const SizedBox(height: 8),
        if (rows.isEmpty) Text(t.noResults),
        for (final row in rows) ...[
          widget.clinics
              ? FacilityTile(FacilityBrief.fromJson(row))
              : DoctorTile(DoctorCard.fromJson(row)),
          const SizedBox(height: 10),
        ],
        if (_error != null) ErrorBanner(_error!),
        if (_hasMore)
          OutlinedButton(
            onPressed: _loading ? null : _loadMore,
            child: _loading
                ? const SizedBox.square(
                    dimension: 20,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : Text(t.loadMore),
          ),
      ],
    );
  }
}
