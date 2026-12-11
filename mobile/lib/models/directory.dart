/// Public directory data (search results, doctor and clinic pages).
library;

List<Map<String, dynamic>> _list(Object? value) =>
    (value as List<dynamic>? ?? const []).cast<Map<String, dynamic>>();

class Named {
  const Named(this.id, this.name);

  factory Named.fromJson(Map<String, dynamic> json) =>
      Named(json['id'] as int, json['name'] as String);

  final int id;
  final String name;
}

class FacilityBrief {
  const FacilityBrief({
    required this.id,
    required this.kind,
    required this.name,
    required this.districtName,
    required this.address,
    required this.landmark,
  });

  factory FacilityBrief.fromJson(Map<String, dynamic> json) => FacilityBrief(
    id: json['id'] as int,
    kind: json['kind'] as String,
    name: json['name'] as String,
    districtName: (json['district_name'] as String?) ?? '',
    address: (json['address'] as String?) ?? '',
    landmark: (json['landmark'] as String?) ?? '',
  );

  final int id;
  final String kind;
  final String name;
  final String districtName;
  final String address;
  final String landmark;
}

class WorkingHours {
  const WorkingHours(this.weekday, this.start, this.end);

  factory WorkingHours.fromJson(Map<String, dynamic> json) => WorkingHours(
    json['weekday'] as int,
    _hhmm(json['start_time'] as String),
    _hhmm(json['end_time'] as String),
  );

  /// Sehati weeks start on Saturday: 0 = Saturday … 6 = Friday.
  final int weekday;
  final String start;
  final String end;

  static String _hhmm(String time) =>
      time.length >= 5 ? time.substring(0, 5) : time;
}

/// Saturday = 0, as in the API.
int sehatiWeekday(DateTime day) => (day.weekday + 1) % 7;

class Service {
  const Service(this.id, this.name, this.priceYer, this.minutes);

  factory Service.fromJson(Map<String, dynamic> json) => Service(
    json['id'] as int,
    json['name'] as String,
    json['price_yer'] as int,
    (json['duration_minutes'] as int?) ?? 15,
  );

  final int id;
  final String name;
  final int priceYer;
  final int minutes;
}

class DoctorCard {
  const DoctorCard({
    required this.id,
    required this.fullName,
    required this.specialties,
    required this.facility,
    required this.hours,
  });

  factory DoctorCard.fromJson(Map<String, dynamic> json) => DoctorCard(
    id: json['id'] as int,
    fullName: json['full_name'] as String,
    specialties: _list(json['specialties']).map(Named.fromJson).toList(),
    facility: json['facility'] == null
        ? null
        : FacilityBrief.fromJson(json['facility'] as Map<String, dynamic>),
    hours: _list(json['working_hours']).map(WorkingHours.fromJson).toList(),
  );

  final int id;
  final String fullName;
  final List<Named> specialties;
  final FacilityBrief? facility;
  final List<WorkingHours> hours;

  String get specialtyText => specialties.map((s) => s.name).join('، ');

  bool worksOn(DateTime day) =>
      hours.any((h) => h.weekday == sehatiWeekday(day));
}

class TodayQueue {
  const TodayQueue({
    required this.worksToday,
    required this.remoteQueue,
    required this.queueId,
    required this.status,
    required this.waiting,
    required this.servingNumber,
  });

  factory TodayQueue.fromJson(Map<String, dynamic> json) => TodayQueue(
    worksToday: json['works_today'] as bool,
    remoteQueue: json['remote_queue'] as bool,
    queueId: json['queue_id'] as int?,
    status: json['queue_status'] as String,
    waiting: json['waiting'] as int,
    servingNumber: json['serving_number'] as int?,
  );

  final bool worksToday;
  final bool remoteQueue;
  final int? queueId;
  final String status;
  final int waiting;
  final int? servingNumber;
}

class DoctorProfile extends DoctorCard {
  const DoctorProfile({
    required super.id,
    required super.fullName,
    required super.specialties,
    required super.facility,
    required super.hours,
    required this.bio,
    required this.services,
    required this.facilityPhone,
    required this.today,
  });

  factory DoctorProfile.fromJson(Map<String, dynamic> json) {
    final card = DoctorCard.fromJson(json);
    return DoctorProfile(
      id: card.id,
      fullName: card.fullName,
      specialties: card.specialties,
      facility: card.facility,
      hours: card.hours,
      bio: (json['bio'] as String?) ?? '',
      services: _list(json['services']).map(Service.fromJson).toList(),
      facilityPhone: (json['facility_phone'] as String?) ?? '',
      today: json['today'] == null
          ? null
          : TodayQueue.fromJson(json['today'] as Map<String, dynamic>),
    );
  }

  final String bio;
  final List<Service> services;
  final String facilityPhone;
  final TodayQueue? today;
}

class FacilityProfile {
  const FacilityProfile({
    required this.brief,
    required this.phone,
    required this.description,
    required this.services,
    required this.doctors,
  });

  factory FacilityProfile.fromJson(Map<String, dynamic> json) =>
      FacilityProfile(
        brief: FacilityBrief.fromJson(json),
        phone: (json['phone'] as String?) ?? '',
        description: (json['description'] as String?) ?? '',
        services: _list(json['services']).map(Service.fromJson).toList(),
        doctors: _list(json['doctors']).map(DoctorCard.fromJson).toList(),
      );

  final FacilityBrief brief;
  final String phone;
  final String description;
  final List<Service> services;
  final List<DoctorCard> doctors;
}

class Page<T> {
  const Page(this.count, this.results, this.hasMore);

  factory Page.fromJson(
    Map<String, dynamic> json,
    T Function(Map<String, dynamic>) item,
  ) => Page(
    json['count'] as int,
    _list(json['results']).map(item).toList(),
    json['next'] != null,
  );

  final int count;
  final List<T> results;
  final bool hasMore;
}
