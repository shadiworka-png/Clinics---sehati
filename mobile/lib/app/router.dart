import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../account/legal.dart';
import '../auth/auth_controller.dart';
import '../l10n/gen/app_localizations.dart';
import '../screens/appointment_screen.dart';
import '../screens/account_screen.dart';
import '../screens/appointments_screen.dart';
import '../screens/doctor_screen.dart';
import '../screens/facility_screen.dart';
import '../screens/family_screen.dart';
import '../screens/home_screen.dart';
import '../screens/invoices_screen.dart';
import '../screens/login_screen.dart';
import '../screens/profile_screen.dart';
import '../screens/record_screen.dart';
import '../screens/search_screen.dart';
import 'providers.dart';

int _id(GoRouterState state) =>
    int.tryParse(state.pathParameters['id'] ?? '') ?? 0;

/// Pages that show the patient's own data.
bool needsSignIn(String path) =>
    path.startsWith('/appointments') ||
    path.startsWith('/account') ||
    path.startsWith('/record');

final routerProvider = Provider<GoRouter>((ref) {
  // Checked on each navigation. (Refreshing the router on every sign-in change would
  // rebuild the pages on the stack, including the login screen in mid-flow.)
  return GoRouter(
    redirect: (context, state) {
      final auth = ref.read(authProvider);
      if (auth is SignedOut && needsSignIn(state.uri.path)) {
        return Uri(
          path: '/login',
          queryParameters: {'next': state.uri.toString()},
        ).toString();
      }
      return null;
    },
    routes: [
      ShellRoute(
        builder: (context, state, child) =>
            _Shell(location: state.uri.path, child: child),
        routes: [
          GoRoute(path: '/', builder: (context, state) => const HomeScreen()),
          GoRoute(
            path: '/appointments',
            builder: (context, state) => const AppointmentsScreen(),
          ),
          GoRoute(
            path: '/account',
            builder: (context, state) => const AccountScreen(),
          ),
        ],
      ),
      GoRoute(
        path: '/account/profile',
        builder: (context, state) => const ProfileScreen(),
      ),
      GoRoute(
        path: '/account/invoices',
        builder: (context, state) => const InvoicesScreen(),
      ),
      GoRoute(
        path: '/account/family',
        builder: (context, state) => const FamilyScreen(),
      ),
      GoRoute(
        path: '/account/family/new',
        builder: (context, state) => const FamilyMemberScreen(),
      ),
      GoRoute(
        path: '/account/family/:id',
        builder: (context, state) => FamilyMemberScreen(id: _id(state)),
      ),
      GoRoute(
        path: '/appointments/:id',
        builder: (context, state) => AppointmentScreen(
          id: _id(state),
          justBooked: state.uri.queryParameters['new'] == '1',
        ),
      ),
      GoRoute(
        path: '/record',
        builder: (context, state) => RecordScreen(
          initialTab: int.tryParse(state.uri.queryParameters['tab'] ?? '') ?? 0,
        ),
      ),
      GoRoute(
        path: '/legal/:doc',
        builder: (context, state) =>
            LegalScreen(name: state.pathParameters['doc'] ?? 'terms'),
      ),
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

class _Shell extends StatelessWidget {
  const _Shell({required this.location, required this.child});

  final String location;
  final Widget child;

  static const _tabs = ['/', '/appointments', '/account'];

  @override
  Widget build(BuildContext context) {
    final t = AppLocalizations.of(context);
    final index = _tabs.indexOf(location).clamp(0, _tabs.length - 1);
    return Scaffold(
      body: child,
      bottomNavigationBar: NavigationBar(
        selectedIndex: index,
        onDestinationSelected: (i) => context.go(_tabs[i]),
        destinations: [
          NavigationDestination(
            key: const Key('tab-home'),
            icon: const Icon(Icons.home_outlined),
            selectedIcon: const Icon(Icons.home),
            label: t.navHome,
          ),
          NavigationDestination(
            key: const Key('tab-appointments'),
            icon: const Icon(Icons.event_note_outlined),
            selectedIcon: const Icon(Icons.event_note),
            label: t.navAppointments,
          ),
          NavigationDestination(
            key: const Key('tab-account'),
            icon: const Icon(Icons.person_outline),
            selectedIcon: const Icon(Icons.person),
            label: t.navAccount,
          ),
        ],
      ),
    );
  }
}
