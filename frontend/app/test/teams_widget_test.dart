import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:algoverse/core/storage/token_storage.dart';
import 'package:algoverse/features/teams/presentation/pages/faculty_team_detail_page.dart';
import 'package:algoverse/features/teams/presentation/pages/student_teams_page.dart';
import 'package:algoverse/features/teams/presentation/widgets/create_team_dialog.dart';

void main() {
  setUp(() async {
    TestWidgetsFlutterBinding.ensureInitialized();
    SharedPreferences.setMockInitialValues({});
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
      const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'),
      (MethodCall methodCall) async => null,
    );
    await TokenStorage.saveTokens(
      accessToken: 'test-teams-token',
      refreshToken: 'test-teams-refresh',
      role: 'TEACHER',
    );
  });

  // ---------------------------------------------------------------------------
  // 1. Faculty "Create team" sheet with validation at Size(360, 800)
  // ---------------------------------------------------------------------------
  testWidgets(
    'Faculty CreateTeamDialog renders without overflow at 360x800 and validates input',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: CreateTeamDialog(
              activeTeamsCount: 2,
              onCreated: _noop,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // Title & visibility buttons
      expect(find.text('Create New Team'), findsOneWidget);
      expect(find.text('PUBLIC'), findsOneWidget);
      expect(find.text('PRIVATE'), findsOneWidget);

      // Default PRIVATE -> Capacity field visible
      expect(find.text('Capacity (10 – 500 students)'), findsOneWidget);

      // Verify no overflow
      expect(tester.takeException(), isNull);

      // Tap PUBLIC -> capacity field disappears
      await tester.tap(find.text('PUBLIC'));
      await tester.pumpAndSettle();
      expect(find.text('Capacity (10 – 500 students)'), findsNothing);

      // Tap PRIVATE -> capacity field reappears
      await tester.tap(find.text('PRIVATE'));
      await tester.pumpAndSettle();
      expect(find.text('Capacity (10 – 500 students)'), findsOneWidget);

      // Enter short name (< 3 chars)
      await tester.enterText(find.byType(TextFormField).first, 'AB');
      await tester.pumpAndSettle();

      // Create button is disabled
      final button = tester.widget<FilledButton>(find.byType(FilledButton));
      expect(button.onPressed, isNull);

      // Enter valid name
      await tester.enterText(find.byType(TextFormField).first, 'Algorithms Cohort A');
      await tester.pumpAndSettle();

      final enabledButton = tester.widget<FilledButton>(find.byType(FilledButton));
      expect(enabledButton.onPressed, isNotNull);

      expect(tester.takeException(), isNull);
    },
  );

  // ---------------------------------------------------------------------------
  // 2. Faculty Team detail with Members, Requests, Announcements at Size(360, 800)
  // ---------------------------------------------------------------------------
  testWidgets(
    'FacultyTeamDetailPage renders all tabs without overflow at 360x800',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final dummyTeam = {
        'id': 'team-123',
        'teacher_id': 'teach-456',
        'teacher_name': 'Dr. Alan Turing',
        'name': 'CS301 - Advanced Graph Algorithms & Computability',
        'description': 'Rigorous study of graph algorithms, network flow, and complexity.',
        'subject': 'Graph Theory',
        'visibility': 'PRIVATE',
        'class_code': 'GRF890',
        'capacity': 50,
        'accepting_requests': true,
        'is_active': true,
        'member_count': 2,
        'members': [
          {
            'id': 'm-1',
            'student_id': 's-1',
            'student_name': 'Grace Hopper',
            'student_email': 'grace.hopper@example.com',
            'joined_at': '2026-10-20T10:00:00Z',
            'status': 'ACTIVE',
          },
          {
            'id': 'm-2',
            'student_id': 's-2',
            'student_name': 'Donald Knuth',
            'student_email': 'donald.knuth@example.com',
            'joined_at': '2026-10-21T11:00:00Z',
            'status': 'ACTIVE',
          },
        ],
        'pending_requests': [
          {
            'request_id': 'req-1',
            'student_id': 's-3',
            'student_name': 'Ada Lovelace',
            'student_email': 'ada.lovelace@example.com',
            'message': 'Excited to join this research seminar.',
            'created_at': '2026-10-24T09:00:00Z',
          },
        ],
        'announcements': [
          {
            'id': 'a-1',
            'team_id': 'team-123',
            'teacher_id': 'teach-456',
            'teacher_name': 'Dr. Alan Turing',
            'title': 'Dijkstra and A* Lab Assignment Posted',
            'message': 'Please review the assignment specifications before Friday.',
            'created_at': '2026-10-23T14:30:00Z',
          },
        ],
        'created_at': '2026-10-15T08:00:00Z',
        'updated_at': '2026-10-15T08:00:00Z',
      };

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('teams/team-123')) {
          return http.Response(
            jsonEncode(dummyTeam),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('{}', 200, headers: {'content-type': 'application/json'});
      });


      await http.runWithClient(
        () async {
          await tester.pumpWidget(
            const MaterialApp(
              home: FacultyTeamDetailPage(teamId: 'team-123'),
            ),
          );
          await tester.pump();
          await tester.pumpAndSettle();

          // Header
          expect(find.text('PRIVATE'), findsOneWidget);
          expect(find.text('ACTIVE'), findsOneWidget);
          expect(find.text('GRF890'), findsOneWidget);
          expect(find.text('Class Code: '), findsOneWidget);
          expect(find.text('Accepting Requests'), findsOneWidget);

          // Tab 1: Members (2)
          expect(find.text('Grace Hopper'), findsOneWidget);
          expect(find.text('Donald Knuth'), findsOneWidget);
          expect(tester.takeException(), isNull);

          // Tab 2: Requests (1)
          await tester.tap(find.text('Requests (1)'));
          await tester.pumpAndSettle();
          expect(find.text('Ada Lovelace'), findsOneWidget);
          expect(find.text('Excited to join this research seminar.'), findsOneWidget);
          expect(find.text('Approve'), findsOneWidget);
          expect(find.text('Reject'), findsOneWidget);
          expect(tester.takeException(), isNull);

          // Tab 3: Announcements (1)
          await tester.ensureVisible(find.text('Announcements (1)'));
          await tester.tap(find.text('Announcements (1)'));
          await tester.pumpAndSettle();
          expect(find.text('Dijkstra and A* Lab Assignment Posted'), findsOneWidget);
          expect(find.text('New Announcement'), findsOneWidget);
          expect(tester.takeException(), isNull);

          // Tab 4: Settings
          await tester.ensureVisible(find.text('Settings'));
          await tester.tap(find.text('Settings'));
          await tester.pumpAndSettle();
          expect(find.text('Team Configuration'), findsOneWidget);
          expect(find.text('Archive Team'), findsOneWidget);
          expect(tester.takeException(), isNull);
        },
        () => mockClient,
      );
    },
  );

  // ---------------------------------------------------------------------------
  // 3. Student Discover list + "Join with code" sheet at Size(360, 800)
  // ---------------------------------------------------------------------------
  testWidgets(
    'StudentTeamsPage Discover tab renders and opens Join with code sheet at 360x800',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final dummyDiscover = [
        {
          'id': 'pub-1',
          'name': 'Competitive Programming Club',
          'description': 'Weekly practice sessions on Codeforces and LeetCode problems.',
          'subject': 'Competitive Programming',
          'teacher_id': 'teach-1',
          'teacher_name': 'Prof. Linus Torvalds',
          'teacher_designation': 'Distinguished Professor',
          'member_count': 42,
          'is_member': false,
          'created_at': '2026-10-10T10:00:00Z',
        },
        {
          'id': 'pub-2',
          'name': 'Open DSA Discussion Cohort',
          'description': 'Peer review and algorithm visualization discussions.',
          'subject': 'Data Structures',
          'teacher_id': 'teach-2',
          'teacher_name': 'Prof. Barbara Liskov',
          'teacher_designation': 'Turing Fellow',
          'member_count': 88,
          'is_member': true,
          'created_at': '2026-10-12T10:00:00Z',
        },
      ];

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('teams/discover')) {
          return http.Response(
            jsonEncode(dummyDiscover),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        if (request.url.path.contains('teams/joined')) {
          return http.Response(
            jsonEncode([]),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('[]', 200, headers: {'content-type': 'application/json'});
      });


      await http.runWithClient(
        () async {
          await tester.pumpWidget(
            const MaterialApp(
              home: StudentTeamsPage(),
            ),
          );
          await tester.pump();
          await tester.pumpAndSettle();

          // Search bar and cards
          expect(find.byType(TextField), findsOneWidget);
          expect(find.text('Competitive Programming Club'), findsOneWidget);
          expect(find.text('Prof. Linus Torvalds • Distinguished Professor'), findsOneWidget);
          expect(find.text('Join Team'), findsOneWidget);
          expect(find.text('Joined'), findsOneWidget);
          expect(tester.takeException(), isNull);

          // Tap "Join with code" action in top bar
          await tester.tap(find.text('Join with code'));
          await tester.pumpAndSettle();

          // Bottom sheet renders without overflow
          expect(find.text('Join Private Team'), findsOneWidget);
          expect(find.text('6-Character Class Code'), findsOneWidget);
          expect(find.text('Note for Faculty (Optional)'), findsOneWidget);
          expect(find.text('Submit Request'), findsOneWidget);
          expect(tester.takeException(), isNull);
        },
        () => mockClient,
      );
    },
  );

  // ---------------------------------------------------------------------------
  // 4. Student "My Teams" list with announcement preview at Size(360, 800)
  // ---------------------------------------------------------------------------
  testWidgets(
    'StudentTeamsPage My Teams tab renders announcement preview without overflow at 360x800',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final dummyJoined = [
        {
          'id': 'joined-1',
          'name': 'Algorithms Section 4B',
          'description': 'Official course cohort for Fall 2026.',
          'subject': 'Data Structures',
          'visibility': 'PRIVATE',
          'teacher_id': 'teach-3',
          'teacher_name': 'Prof. Claude Shannon',
          'teacher_designation': 'Professor of CS',
          'member_count': 35,
          'joined_at': '2026-10-18T12:00:00Z',
          'status': 'ACTIVE',
          'last_announcement': {
            'id': 'ann-99',
            'team_id': 'joined-1',
            'teacher_id': 'teach-3',
            'teacher_name': 'Prof. Claude Shannon',
            'title': 'Midterm Review Session on Zoom',
            'message': 'We will solve dynamic programming practice problems tonight at 7 PM.',
            'created_at': '2026-10-24T08:00:00Z',
          },
        },
      ];

      final mockClient = MockClient((request) async {
        if (request.url.path.contains('teams/joined')) {
          return http.Response(
            jsonEncode(dummyJoined),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        if (request.url.path.contains('teams/discover')) {
          return http.Response(
            jsonEncode([]),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
        return http.Response('[]', 200, headers: {'content-type': 'application/json'});
      });


      await http.runWithClient(
        () async {
          await tester.pumpWidget(
            const MaterialApp(
              home: StudentTeamsPage(),
            ),
          );
          await tester.pump();
          await tester.pumpAndSettle();

          // Switch to My Teams tab
          await tester.tap(find.text('My Teams'));
          await tester.pumpAndSettle();

          // Team details rendered
          expect(find.text('Algorithms Section 4B'), findsOneWidget);
          expect(find.text('Led by Prof. Claude Shannon'), findsOneWidget);
          expect(find.text('PRIVATE'), findsOneWidget);

          // Announcement preview rendered
          expect(find.text('Midterm Review Session on Zoom'), findsOneWidget);
          expect(
            find.text('We will solve dynamic programming practice problems tonight at 7 PM.'),
            findsOneWidget,
          );

          // Verify 0 overflow exception
          expect(tester.takeException(), isNull);
        },
        () => mockClient,
      );
    },
  );
}

void _noop() {}
