/// Appointments, as returned by `appointments/` and `me/appointments/`.
library;

/// Yemen time (Asia/Aden, UTC+3 all year). Dates in the API are Yemen dates.
DateTime nowInAden() => DateTime.now().toUtc().add(const Duration(hours: 3));

String isoDate(DateTime day) =>
    '${day.year.toString().padLeft(4, '0')}-${day.month.toString().padLeft(2, '0')}-${day.day.toString().padLeft(2, '0')}';

DateTime todayInAden() {
  final now = nowInAden();
  return DateTime.utc(now.year, now.month, now.day);
}

class Slot {
  const Slot(this.start, this.end, this.available);

  factory Slot.fromJson(Map<String, dynamic> json) => Slot(
    json['start'] as String,
    json['end'] as String,
    json['available'] as bool,
  );

  final String start;
  final String end;
  final bool available;
}

class PatientRef {
  const PatientRef(this.id, this.fullName, [this.relationship = '']);

  factory PatientRef.fromJson(Map<String, dynamic> json) => PatientRef(
    json['id'] as int,
    json['full_name'] as String,
    (json['relationship'] as String?) ?? '',
  );

  final int id;
  final String fullName;
  final String relationship;
}

class Appointment {
  const Appointment({
    required this.id,
    required this.kind,
    required this.status,
    required this.date,
    required this.slotStart,
    required this.queueNumber,
    required this.patient,
    required this.doctorId,
    required this.doctorName,
    required this.facilityId,
    required this.facilityName,
    required this.facilityAddress,
    required this.serviceName,
    required this.priceYer,
    required this.canCancel,
  });

  factory Appointment.fromJson(Map<String, dynamic> json) {
    final doctor = json['doctor'] as Map<String, dynamic>;
    final facility = json['facility'] as Map<String, dynamic>;
    final service = json['service'] as Map<String, dynamic>?;
    return Appointment(
      id: json['id'] as int,
      kind: json['kind'] as String,
      status: json['status'] as String,
      date: json['date'] as String,
      slotStart: json['slot_start'] as String?,
      queueNumber: json['queue_number'] as int?,
      patient: PatientRef.fromJson(json['patient'] as Map<String, dynamic>),
      doctorId: doctor['id'] as int,
      doctorName: doctor['full_name'] as String,
      facilityId: facility['id'] as int,
      facilityName: facility['name'] as String,
      facilityAddress: [
        facility['address'] as String? ?? '',
        facility['landmark'] as String? ?? '',
      ].where((s) => s.isNotEmpty).join(' · '),
      serviceName: service?['name'] as String?,
      priceYer: service?['price_yer'] as int?,
      canCancel: json['can_cancel'] as bool,
    );
  }

  final int id;

  /// "scheduled" or "queue".
  final String kind;

  /// booked, checked_in, called, in_consultation, done, cancelled, no_show.
  final String status;
  final String date;
  final String? slotStart;
  final int? queueNumber;
  final PatientRef patient;
  final int doctorId;
  final String doctorName;
  final int facilityId;
  final String facilityName;
  final String facilityAddress;
  final String? serviceName;
  final int? priceYer;
  final bool canCancel;

  static const active = {'booked', 'checked_in', 'called', 'in_consultation'};

  bool get isActive => active.contains(status);
  bool get isToday => date == isoDate(todayInAden());
}
