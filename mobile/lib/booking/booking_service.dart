import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/api_client.dart';
import '../api/api_error.dart';
import '../app/providers.dart';
import '../cache/cached.dart';
import '../models/booking.dart';

class BookingRequest {
  const BookingRequest({
    required this.doctorId,
    required this.queue,
    required this.date,
    this.slotStart,
    this.serviceId,
    this.patientId,
  });

  final int doctorId;
  final bool queue;
  final String date;
  final String? slotStart;
  final int? serviceId;

  /// Null books for the account holder.
  final int? patientId;

  Map<String, Object?> toJson() => {
    'kind': queue ? 'queue' : 'scheduled',
    'doctor': doctorId,
    'source': 'app',
    'service': ?serviceId,
    'patient': ?patientId,
    if (!queue) 'date': date,
    if (!queue) 'slot_start': slotStart,
  };
}

class BookingService {
  BookingService(this._api, this._onChanged);

  final ApiClient _api;
  final void Function() _onChanged;

  /// Books a visit. If the connection drops mid-request the server may still have made the
  /// booking, so before reporting a failure we look for it in "my appointments": the
  /// patient never ends up booking twice by tapping again.
  Future<Appointment> book(BookingRequest request) async {
    try {
      final created = await _api.postJson('appointments/', request.toJson());
      _onChanged();
      return Appointment.fromJson(created);
    } on ApiError catch (e) {
      if (!e.offline) rethrow;
      final found = await _findMade(request);
      if (found == null) rethrow;
      _onChanged();
      return found;
    }
  }

  Future<Appointment?> _findMade(BookingRequest request) async {
    try {
      final page = await _api.getJson(
        'me/appointments/',
        query: {'when': 'upcoming'},
      );
      final rows = (page['results'] as List? ?? const [])
          .cast<Map<String, dynamic>>();
      for (final row in rows) {
        final a = Appointment.fromJson(row);
        final samePatient =
            request.patientId == null || a.patient.id == request.patientId;
        final sameTime = request.queue
            ? a.kind == 'queue'
            : a.kind == 'scheduled' && a.slotStart == request.slotStart;
        if (a.doctorId == request.doctorId &&
            a.date == request.date &&
            a.isActive &&
            samePatient &&
            sameTime) {
          return a;
        }
      }
    } on ApiError {
      // Still offline: the caller reports the original failure.
    }
    return null;
  }

  Future<Appointment> cancel(int id) async {
    final body = await _api.postJson('appointments/$id/cancel/', const {});
    _onChanged();
    return Appointment.fromJson(body);
  }
}

final bookingServiceProvider = Provider<BookingService>((ref) {
  return BookingService(ref.watch(apiClientProvider), () {
    ref.invalidate(cachedJsonProvider(upcomingPath));
    ref.invalidate(cachedJsonProvider(pastPath));
  });
});

final upcomingPath = apiPath('me/appointments/', {'when': 'upcoming'});
final pastPath = apiPath('me/appointments/', {'when': 'past'});

/// Free and taken times for a doctor on a day: always live, never cached.
final slotsProvider = FutureProvider.autoDispose.family<List<Slot>, String>((
  ref,
  path,
) async {
  final body = await ref.read(apiClientProvider).getJson(path);
  return (body['slots'] as List)
      .cast<Map<String, dynamic>>()
      .map(Slot.fromJson)
      .toList();
});

/// The account holder and the family members they can book for.
final bookablePatientsProvider = FutureProvider.autoDispose<List<PatientRef>>((
  ref,
) async {
  final api = ref.read(apiClientProvider);
  final family = await api.getAny('me/dependents/');
  final rows = family is Map
      ? (family['results'] as List? ?? const [])
      : (family as List? ?? const []);
  return rows.cast<Map<String, dynamic>>().map(PatientRef.fromJson).toList();
});
