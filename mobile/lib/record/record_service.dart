import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../app/providers.dart';
import '../models/labs.dart';
import '../models/prescriptions.dart';
import '../models/record.dart';

/// Whose record is shown: null for the account holder, or a family member's id.
final recordPatientProvider = NotifierProvider<RecordPatient, int?>(
  RecordPatient.new,
);

class RecordPatient extends Notifier<int?> {
  @override
  int? build() => null;
  void set(int? id) => state = id;
}

String _q(int? patient) => patient == null ? '' : '?patient=$patient';

List<Map<String, dynamic>> _rows(Object? data) {
  final list = data is Map
      ? (data['results'] as List? ?? const [])
      : (data as List? ?? const []);
  return list.cast<Map<String, dynamic>>();
}

// Medical data is read live from the server every time and never written to the cache.

final medicalRecordProvider = FutureProvider.autoDispose<MedicalRecord>((
  ref,
) async {
  final patient = ref.watch(recordPatientProvider);
  final api = ref.read(apiClientProvider);
  final json = await api.getJson('me/record/${_q(patient)}');
  final files = await api.getAny('me/record/attachments/${_q(patient)}');
  return MedicalRecord(
    Named.fromJson(json['patient'] as Map<String, dynamic>?, 'full_name'),
    MedicalProfile.fromJson(json['profile'] as Map<String, dynamic>?),
    [
      for (final v in (json['visits'] as List? ?? const []))
        Visit.fromJson(v as Map<String, dynamic>),
    ],
    _rows(files).map(Attachment.fromJson).toList(),
  );
});

final consentsProvider = FutureProvider.autoDispose<List<Consent>>((ref) async {
  final patient = ref.watch(recordPatientProvider);
  final data = await ref
      .read(apiClientProvider)
      .getAny('me/consents/${_q(patient)}');
  return _rows(data).map(Consent.fromJson).toList();
});

/// Requests for every record this account speaks for (own and family), so none is missed.
final consentRequestsProvider =
    FutureProvider.autoDispose<List<ConsentRequest>>((ref) async {
      final data = await ref
          .read(apiClientProvider)
          .getAny('me/consent-requests/');
      return _rows(data).map(ConsentRequest.fromJson).toList();
    });

final accessLogProvider = FutureProvider.autoDispose<List<AccessLogEntry>>((
  ref,
) async {
  final patient = ref.watch(recordPatientProvider);
  final data = await ref
      .read(apiClientProvider)
      .getAny('me/record/access-log/${_q(patient)}');
  return _rows(data).map(AccessLogEntry.fromJson).toList();
});

final labOrdersProvider = FutureProvider.autoDispose<List<LabOrder>>((
  ref,
) async {
  final patient = ref.watch(recordPatientProvider);
  final data = await ref
      .read(apiClientProvider)
      .getAny('me/lab-orders/${_q(patient)}');
  return _rows(data)
      .map(LabOrder.fromJson)
      .where((o) => o.status != 'expired')
      .toList();
});

/// Labs that perform every test of an order, cheapest first.
final labChoicesProvider = FutureProvider.autoDispose
    .family<List<LabChoice>, int>((ref, orderId) async {
      final data = await ref
          .read(apiClientProvider)
          .getAny('me/lab-orders/$orderId/labs/');
      return _rows(data).map(LabChoice.fromJson).toList();
    });

final prescriptionsProvider = FutureProvider.autoDispose<List<Prescription>>((
  ref,
) async {
  final patient = ref.watch(recordPatientProvider);
  final data = await ref
      .read(apiClientProvider)
      .getAny('me/prescriptions/${_q(patient)}');
  return _rows(data).map(Prescription.fromJson).toList();
});

/// Pharmacies that report having medicines still due, most complete first.
final pharmacyChoicesProvider = FutureProvider.autoDispose
    .family<List<PharmacyChoice>, int>((ref, rxId) async {
      final data = await ref
          .read(apiClientProvider)
          .getAny('me/prescriptions/$rxId/pharmacies/');
      return _rows(data).map(PharmacyChoice.fromJson).toList();
    });

class RecordService {
  RecordService(this._ref);
  final Ref _ref;

  Future<void> revoke(int consentId) async {
    await _ref
        .read(apiClientProvider)
        .postJson('me/consents/$consentId/revoke/');
    _ref
      ..invalidate(consentsProvider)
      ..invalidate(accessLogProvider);
  }

  Future<void> answer(int requestId, {required bool accept}) async {
    final verb = accept ? 'accept' : 'decline';
    await _ref.read(apiClientProvider).postJson(
      'me/consent-requests/$requestId/$verb/',
      {'method': 'app'},
    );
    _ref
      ..invalidate(consentRequestsProvider)
      ..invalidate(consentsProvider)
      ..invalidate(accessLogProvider);
  }

  Future<void> chooseLab(int orderId, int labId) async {
    await _ref.read(apiClientProvider).postJson(
      'me/lab-orders/$orderId/choose-lab/',
      {'lab': labId},
    );
    _ref.invalidate(labOrdersProvider);
  }

  Future<void> cancelLabOrder(int orderId) async {
    await _ref
        .read(apiClientProvider)
        .postJson('me/lab-orders/$orderId/cancel/');
    _ref.invalidate(labOrdersProvider);
  }
}

final recordServiceProvider = Provider<RecordService>(RecordService.new);
