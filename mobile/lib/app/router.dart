import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../screens/doctor_screen.dart';
import '../screens/facility_screen.dart';
import '../screens/home_screen.dart';
import '../screens/login_screen.dart';
import '../screens/search_screen.dart';

int _id(GoRouterState state) =>
    int.tryParse(state.pathParameters['id'] ?? '') ?? 0;

final routerProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    routes: [
      GoRoute(path: '/', builder: (context, state) => const HomeScreen()),
      GoRoute(
        path: '/login',
        builder: (context, state) =>
            LoginScreen(next: state.uri.queryParameters['next']),
      ),
      GoRoute(
        path: '/search',
        builder: (context, state) => SearchScreen(
          initialQuery: state.uri.queryParameters['q'] ?? '',
          initialSpecialty: int.tryParse(
            state.uri.queryParameters['specialty'] ?? '',
          ),
        ),
      ),
      GoRoute(
        path: '/doctors/:id',
        builder: (context, state) => DoctorScreen(id: _id(state)),
      ),
      GoRoute(
        path: '/clinics/:id',
        builder: (context, state) => FacilityScreen(id: _id(state)),
      ),
    ],
  );
});
