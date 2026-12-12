import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_error.dart';
import '../app/providers.dart';
import '../booking/booking_service.dart';
import '../push/push_controller.dart';
import '../models/patient.dart';

/// The account holder's own patient profile; null until they fill it in.
final myProfileProvider = FutureProvider.autoDispose<Patient?>((ref) async {
  try {
    final json = await ref.read(apiClientProvider).getJson('me/patient/');
    return Patient.fromJson(json);
  } on ApiError catch (e) {
    if (e.status == 404) return null;
    rethrow;
  }
});

/// Family members this account manages (children, elderly parents).
final familyProvider = FutureProvider.autoDispose<List<Patient>>((ref) async {
  final rows = await ref.read(apiClientProvider).getAny('me/dependents/');
  final list = rows is Map
      ? (rows['results'] as List? ?? const [])
      : (rows as List? ?? const []);
  return list.cast<Map<String, dynamic>>().map(Patient.fromJson).toList();
});

/// Family member by id, for the edit form.
final familyMemberProvider = FutureProvider.autoDispose.family<Patient, int>((
  ref,
  id,
) async {
  final json = await ref.read(apiClientProvider).getJson('me/dependents/$id/');
  return Patient.fromJson(json);
});

class AccountService {
  AccountService(this._ref);

  final Ref _ref;

  /// "Delete my account": the server stops sign-in at once and staff finish the deletion
  /// within 30 days. Push is switched off first, while the session still works.
  Future<void> requestDeletion() async {
    await _ref.read(pushRegistrationProvider).unregister();
    final api = _ref.read(apiClientProvider);
    await api.guard(
      () =>
          api.dio.post<void>('me/deletion-request/', data: <String, Object>{}),
    );
    await _ref.read(authProvider.notifier).logout();
  }

  Future<Patient> saveProfile(PatientInput input) async {
    final json = await _ref
        .read(apiClientProvider)
        .putJson('me/patient/', input.toJson());
    _ref.invalidate(myProfileProvider);
    return Patient.fromJson(json);
  }

  Future<Patient> addFamilyMember(PatientInput input) async {
    final json = await _ref
        .read(apiClientProvider)
        .postJson('me/dependents/', input.toJson());
    _familyChanged();
    return Patient.fromJson(json);
  }

  Future<Patient> updateFamilyMember(int id, PatientInput input) async {
    final json = await _ref
        .read(apiClientProvider)
        .patchJson('me/dependents/$id/', input.toJson());
    _familyChanged();
    _ref.invalidate(familyMemberProvider(id));
    return Patient.fromJson(json);
  }

  void _familyChanged() {
    _ref.invalidate(familyProvider);
    _ref.invalidate(bookablePatientsProvider);
  }
}

final accountServiceProvider = Provider<AccountService>(AccountService.new);
