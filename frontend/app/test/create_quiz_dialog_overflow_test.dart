import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:algoverse/features/educator_studio/presentation/pages/educator_studio_page.dart';

void main() {
  testWidgets(
    'CreateQuizDialog renders at 360x800 without RenderFlex overflow',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      await tester.pumpWidget(
        MaterialApp(
          theme: ThemeData(useMaterial3: true),
          home: Scaffold(
            body: CreateQuizDialog(
              onCreated: () {},
            ),
          ),
        ),
      );

      await tester.pumpAndSettle();

      // 1. Verify Dialog Title rendered
      expect(find.text('Create Kahoot-Style Live Quiz'), findsOneWidget);

      // 2. Verify Visibility dropdown
      expect(find.text('Class Only (My Students)'), findsWidgets);

      // 3. Verify Scoring Mode dropdown and shortened label
      expect(find.text('Flat score (100 pts each)'), findsWidgets);

      // 4. Verify NO RenderFlex overflow exception so far
      expect(tester.takeException(), isNull);

      // 5. Scroll through the ListView to test complete layout and verify questions header
      final scrollableFinder = find.byType(Scrollable).first;
      await tester.scrollUntilVisible(
        find.text('Questions & 4 Color Options'),
        100.0,
        scrollable: scrollableFinder,
      );
      await tester.pumpAndSettle();

      // Verify Questions header with + Add Question button
      expect(find.text('Questions & 4 Color Options'), findsOneWidget);
      expect(find.text('+ Add Question'), findsOneWidget);
      expect(tester.takeException(), isNull);

      // Drag further down to verify bottom action buttons (Wrap)
      await tester.drag(scrollableFinder, const Offset(0, -400));
      await tester.pumpAndSettle();
      expect(find.text('Launch Quiz'), findsOneWidget);
      expect(find.text('Cancel'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}

