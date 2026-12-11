/// The medical record as the patient sees it (Phase 4). Never cached on the phone.
library;

class Named {
  const Named(this.id, this.name);
  factory Named.fromJson(Map<String, dynamic>? j, [String key = 'name']) =>
      Named((j?['id'] as int?) ?? 0, (j?[key] as String?) ?? '');
  final int id;
  final String name;
}

class MedicalProfile {
  const MedicalProfile({
    this.bloodType = '',
    this.chronicConditions = '',
    this.allergies = '',
    this.medications = '',
  });
  factory MedicalProfile.fromJson(Map<String, dynamic>? j) => MedicalProfile(
    bloodType: (j?['blood_type'] as String?) ?? '',
    chronicConditions: (j?['chronic_conditions'] as String?) ?? '',
    allergies: (j?['allergies'] as String?) ?? '',
    medications: (j?['medications'] as String?) ?? '',
  );
  final String bloodType;
  final String chronicConditions;
  final String allergies;
  final String medications;
}

class Diagnosis {
  const Diagnosis(this.code, this.labelAr, this.isPrimary, this.note);
  factory Diagnosis.fromJson(Map<String, dynamic> j) => Diagnosis(
    j['code'] as String,
    j['label_ar'] as String,
    j['is_primary'] as bool? ?? false,
    (j['note'] as String?) ?? '',
  );
  final String code;
  final String labelAr;
  final bool isPrimary;
  final String note;
}

class Visit {
  const Visit({
    required this.id,
    required this.date,
    required this.facility,
    required this.doctor,
    required this.complaint,
    required this.examination,
    required this.plan,
    required this.followUp,
    required this.diagnoses,
    required this.addenda,
    required this.edited,
    required this.updatedAt,
  });
  factory Visit.fromJson(Map<String, dynamic> j) => Visit(
    id: j['id'] as int,
    date: DateTime.parse(j['visit_date'] as String),
    facility: Named.fromJson(j['facility'] as Map<String, dynamic>?),
    doctor: Named.fromJson(j['doctor'] as Map<String, dynamic>?, 'full_name'),
    complaint: (j['complaint'] as String?) ?? '',
    examination: (j['examination'] as String?) ?? '',
    plan: (j['plan'] as String?) ?? '',
    followUp: j['follow_up_date'] == null
        ? null
        : DateTime.parse(j['follow_up_date'] as String),
    diagnoses: [
      for (final d in (j['diagnoses'] as List? ?? const []))
        Diagnosis.fromJson(d as Map<String, dynamic>),
    ],
    addenda: [
      for (final a in (j['addenda'] as List? ?? const []))
        (a as Map<String, dynamic>)['text'] as String,
    ],
    edited: j['edited'] as bool? ?? false,
    updatedAt: DateTime.parse(j['updated_at'] as String),
  );
  final int id;
  final DateTime date;
  final Named facility;
  final Named doctor;
  final String complaint;
  final String examination;
  final String plan;
  final DateTime? followUp;
  final List<Diagnosis> diagnoses;
  final List<String> addenda;
  final bool edited;
  final DateTime updatedAt;
}

class Attachment {
  const Attachment(
    this.id,
    this.title,
    this.createdAt,
    this.byPatient,
    this.facility,
  );
  factory Attachment.fromJson(Map<String, dynamic> j) => Attachment(
    j['id'] as int,
    j['title'] as String,
    DateTime.parse(j['created_at'] as String),
    j['by_patient'] as bool? ?? false,
    (j['facility'] as Map<String, dynamic>?)?['name'] as String?,
  );
  final int id;
  final String title;
  final DateTime createdAt;
  final bool byPatient;
  final String? facility;
}

class MedicalRecord {
  const MedicalRecord(this.patient, this.profile, this.visits, this.files);
  final Named patient;
  final MedicalProfile profile;
  final List<Visit> visits;
  final List<Attachment> files;
}

class Consent {
  const Consent({
    required this.id,
    required this.facility,
    required this.doctor,
    required this.method,
    required this.startsAt,
    required this.endsAt,
    required this.active,
  });
  factory Consent.fromJson(Map<String, dynamic> j) => Consent(
    id: j['id'] as int,
    facility: Named.fromJson(j['facility'] as Map<String, dynamic>?),
    doctor: j['doctor'] == null
        ? null
        : Named.fromJson(j['doctor'] as Map<String, dynamic>, 'full_name'),
    method: j['method'] as String,
    startsAt: DateTime.parse(j['starts_at'] as String),
    endsAt: j['ends_at'] == null
        ? null
        : DateTime.parse(j['ends_at'] as String),
    active: j['active'] as bool? ?? false,
  );
  final int id;
  final Named facility;
  final Named? doctor;
  final String method;
  final DateTime startsAt;
  final DateTime? endsAt;
  final bool active;
}

class ConsentRequest {
  const ConsentRequest(this.id, this.patient, this.facility, this.doctor);
  factory ConsentRequest.fromJson(Map<String, dynamic> j) => ConsentRequest(
    j['id'] as int,
    Named.fromJson(j['patient'] as Map<String, dynamic>?, 'full_name'),
    Named.fromJson(j['facility'] as Map<String, dynamic>?),
    Named.fromJson(j['doctor'] as Map<String, dynamic>?, 'full_name'),
  );
  final int id;
  final Named patient;
  final Named facility;
  final Named doctor;
}

class AccessLogEntry {
  const AccessLogEntry({
    required this.id,
    required this.at,
    required this.label,
    required this.who,
    required this.facility,
    required this.emergency,
    required this.bySmsCode,
  });
  factory AccessLogEntry.fromJson(Map<String, dynamic> j) => AccessLogEntry(
    id: j['id'] as int,
    at: DateTime.parse(j['at'] as String),
    label: j['label'] as String,
    who: (j['who'] as String?) ?? '',
    facility: j['facility'] as String?,
    emergency: j['emergency'] as bool? ?? false,
    bySmsCode: j['by_sms_code'] as bool? ?? false,
  );
  final int id;
  final DateTime at;
  final String label;
  final String who;
  final String? facility;
  final bool emergency;
  final bool bySmsCode;
}
