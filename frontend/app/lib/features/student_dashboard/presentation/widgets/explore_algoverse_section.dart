import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../../core/constants/app_routes.dart';
import '../../../../core/network/api_client.dart';
import '../../../../core/storage/token_storage.dart';
import '../../../../core/widgets/report_dialog.dart';

class ExploreAlgoVerseSection extends StatefulWidget {
  const ExploreAlgoVerseSection({super.key});

  @override
  State<ExploreAlgoVerseSection> createState() => _ExploreAlgoVerseSectionState();
}

class _ExploreAlgoVerseSectionState extends State<ExploreAlgoVerseSection> {
  int _selectedTab = 0; // 0 = Public Learning, 1 = University Network, 2 = Teams

  // Public Learning State
  bool _isLoadingContent = false;
  String? _contentError;
  List<dynamic> _publicProblems = [];
  List<dynamic> _publicQuizzes = [];
  final TextEditingController _searchController = TextEditingController();

  // University Network State
  bool _isLoadingInstitutions = false;
  String? _instError;
  List<dynamic> _institutions = [];

  // Teams State
  bool _isLoadingTeams = false;
  String? _teamsError;
  List<dynamic> _joinedTeams = [];
  final TextEditingController _joinCodeController = TextEditingController();
  bool _isJoiningTeam = false;

  @override
  void initState() {
    super.initState();
    _loadTab(0);
  }

  @override
  void dispose() {
    _searchController.dispose();
    _joinCodeController.dispose();
    super.dispose();
  }

  void _loadTab(int index) {
    setState(() => _selectedTab = index);
    if (index == 0 && _publicProblems.isEmpty && _publicQuizzes.isEmpty) {
      _loadPublicContent();
    } else if (index == 1 && _institutions.isEmpty) {
      _loadInstitutions();
    } else if (index == 2 && _joinedTeams.isEmpty) {
      _loadTeams();
    }
  }

  Future<void> _loadPublicContent([String? query]) async {
    setState(() {
      _isLoadingContent = true;
      _contentError = null;
    });
    try {
      final token = await TokenStorage.getAccessToken();
      final res = await ApiClient.getExplorePublicContent(
        query: query,
        accessToken: token,
      );
      if (mounted) {
        setState(() {
          _publicProblems = (res['problems'] as List?) ?? [];
          _publicQuizzes = (res['quizzes'] as List?) ?? [];
          _isLoadingContent = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _contentError = e.toString().replaceAll('Exception: ', '');
          _isLoadingContent = false;
        });
      }
    }
  }

  Future<void> _loadInstitutions() async {
    setState(() {
      _isLoadingInstitutions = true;
      _instError = null;
    });
    try {
      final res = await ApiClient.getInstitutions();
      if (mounted) {
        setState(() {
          _institutions = res;
          _isLoadingInstitutions = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _instError = e.toString().replaceAll('Exception: ', '');
          _isLoadingInstitutions = false;
        });
      }
    }
  }

  Future<void> _loadTeams() async {
    setState(() {
      _isLoadingTeams = true;
      _teamsError = null;
    });
    try {
      final token = await TokenStorage.getAccessToken();
      final res = await ApiClient.getStudentJoinedTeams(accessToken: token);
      if (mounted) {
        setState(() {
          _joinedTeams = res;
          _isLoadingTeams = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _teamsError = e.toString().replaceAll('Exception: ', '');
          _isLoadingTeams = false;
        });
      }
    }
  }

  Future<void> _joinTeamByCode() async {
    final code = _joinCodeController.text.trim().toUpperCase();
    if (code.length < 6) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please enter a valid 6-character team code.')),
      );
      return;
    }

    setState(() => _isJoiningTeam = true);
    try {
      final token = await TokenStorage.getAccessToken();
      final res = await ApiClient.joinTeamByCode(code: code, accessToken: token);
      if (!mounted) return;
      _joinCodeController.clear();
      final status = res['status']?.toString();
      final msg = status == 'PENDING'
          ? 'Join request submitted! Awaiting faculty approval.'
          : 'Successfully joined team!';
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(msg), backgroundColor: const Color(0xFF10B981)),
      );
      _loadTeams();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(e.toString().replaceAll('Exception: ', '')),
          backgroundColor: Colors.red.shade700,
        ),
      );
    } finally {
      if (mounted) setState(() => _isJoiningTeam = false);
    }
  }

  void _verifyEmailModal(String institutionId, String institutionName) {
    final emailController = TextEditingController();
    final otpController = TextEditingController();
    bool otpSent = false;
    bool isSubmitting = false;

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) => StatefulBuilder(
        builder: (modalCtx, setModalState) {
          return Padding(
            padding: EdgeInsets.only(
              bottom: MediaQuery.of(modalCtx).viewInsets.bottom + 20,
              top: 20,
              left: 20,
              right: 20,
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(Icons.verified_user_rounded, color: Colors.indigo.shade700),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Verify Campus Email: $institutionName',
                        style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                if (!otpSent) ...[
                  const Text(
                    'Enter your college-issued email to join your university community and unlock campus-exclusive challenges.',
                    style: TextStyle(fontSize: 13, color: Colors.black87),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: emailController,
                    keyboardType: TextInputType.emailAddress,
                    decoration: const InputDecoration(
                      labelText: 'Institutional Email (e.g. name@univ.edu)',
                      border: OutlineInputBorder(),
                      isDense: true,
                    ),
                  ),
                  const SizedBox(height: 16),
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton(
                      onPressed: isSubmitting
                          ? null
                          : () async {
                              final email = emailController.text.trim();
                              if (email.isEmpty || !email.contains('@')) {
                                ScaffoldMessenger.of(context).showSnackBar(
                                  const SnackBar(content: Text('Please enter a valid university email.')),
                                );
                                return;
                              }
                              setModalState(() => isSubmitting = true);
                              try {
                                final token = await TokenStorage.getAccessToken();
                                // The backend only sends a code to members, so join first.
                                final current = await ApiClient.getUserInstitution(accessToken: token);
                                final currentId = current?['institution_id']?.toString();
                                if (currentId == null) {
                                  await ApiClient.setUserInstitution(
                                    institutionId: institutionId,
                                    accessToken: token,
                                  );
                                } else if (currentId != institutionId) {
                                  throw Exception(
                                    'You already belong to ${current?['institution_name'] ?? 'another institution'}. '
                                    'Change your institution in Profile first.',
                                  );
                                }
                                await ApiClient.sendCollegeEmailOtp(
                                  email: email,
                                  accessToken: token,
                                );
                                setModalState(() {
                                  otpSent = true;
                                  isSubmitting = false;
                                });
                              } catch (e) {
                                setModalState(() => isSubmitting = false);
                                ScaffoldMessenger.of(context).showSnackBar(
                                  SnackBar(
                                    content: Text(e.toString().replaceAll('Exception: ', '')),
                                    backgroundColor: Colors.red.shade700,
                                  ),
                                );
                              }
                            },
                      child: isSubmitting
                          ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
                          : const Text('Send Verification Code'),
                    ),
                  ),
                ] else ...[
                  const Text(
                    'A 6-digit OTP code has been sent to your college email. Enter it below to complete verification:',
                    style: TextStyle(fontSize: 13, color: Colors.black87),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: otpController,
                    keyboardType: TextInputType.number,
                    maxLength: 6,
                    decoration: const InputDecoration(
                      labelText: '6-digit OTP Code',
                      border: OutlineInputBorder(),
                      isDense: true,
                    ),
                  ),
                  const SizedBox(height: 16),
                  SizedBox(
                    width: double.infinity,
                    child: FilledButton(
                      onPressed: isSubmitting
                          ? null
                          : () async {
                              final otp = otpController.text.trim();
                              if (otp.length < 6) return;
                              setModalState(() => isSubmitting = true);
                              try {
                                final token = await TokenStorage.getAccessToken();
                                await ApiClient.confirmCollegeEmailOtp(
                                  email: emailController.text,
                                  otpCode: otp,
                                  accessToken: token,
                                );
                                if (!mounted) return;
                                Navigator.of(ctx).pop();
                                ScaffoldMessenger.of(context).showSnackBar(
                                  const SnackBar(
                                    content: Text('College email verified successfully!'),
                                    backgroundColor: Color(0xFF10B981),
                                  ),
                                );
                                _loadInstitutions();
                              } catch (e) {
                                setModalState(() => isSubmitting = false);
                                ScaffoldMessenger.of(context).showSnackBar(
                                  SnackBar(
                                    content: Text(e.toString().replaceAll('Exception: ', '')),
                                    backgroundColor: Colors.red.shade700,
                                  ),
                                );
                              }
                            },
                      child: isSubmitting
                          ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
                          : const Text('Verify Code'),
                    ),
                  ),
                ],
              ],
            ),
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Section Header
        Row(
          children: [
            Container(
              padding: const EdgeInsets.all(8),
              decoration: BoxDecoration(
                color: Colors.indigo.shade50,
                borderRadius: BorderRadius.circular(10),
              ),
              child: Icon(Icons.explore_rounded, color: Colors.indigo.shade700, size: 22),
            ),
            const SizedBox(width: 12),
            const Text(
              'EXPLORE ALGOVERSE',
              style: TextStyle(
                fontSize: 14,
                fontWeight: FontWeight.bold,
                letterSpacing: 0.8,
                color: Color(0xFF475569),
              ),
            ),
          ],
        ),
        const SizedBox(height: 14),

        // 3-Segmented Pill Selector
        Container(
          padding: const EdgeInsets.all(4),
          decoration: BoxDecoration(
            color: const Color(0xFFF1F5F9),
            borderRadius: BorderRadius.circular(14),
          ),
          child: Row(
            children: [
              _buildTabPill(0, 'Public Learning', Icons.public_rounded),
              _buildTabPill(1, 'University Network', Icons.account_balance_rounded),
              _buildTabPill(2, 'My Teams', Icons.groups_rounded),
            ],
          ),
        ),
        const SizedBox(height: 16),

        // Active Tab View
        if (_selectedTab == 0) _buildPublicLearningView(),
        if (_selectedTab == 1) _buildUniversityNetworkView(),
        if (_selectedTab == 2) _buildTeamsView(),
      ],
    );
  }

  Widget _buildTabPill(int index, String label, IconData icon) {
    final isSelected = _selectedTab == index;
    return Expanded(
      child: GestureDetector(
        onTap: () => _loadTab(index),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 180),
          padding: const EdgeInsets.symmetric(vertical: 10),
          decoration: BoxDecoration(
            color: isSelected ? Colors.white : Colors.transparent,
            borderRadius: BorderRadius.circular(10),
            boxShadow: isSelected
                ? [
                    BoxShadow(
                      color: Colors.black.withOpacity(0.06),
                      blurRadius: 4,
                      offset: const Offset(0, 2),
                    ),
                  ]
                : null,
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(
                icon,
                size: 16,
                color: isSelected ? Colors.indigo.shade700 : Colors.grey.shade600,
              ),
              const SizedBox(width: 6),
              Flexible(
                child: Text(
                  label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: isSelected ? FontWeight.bold : FontWeight.w500,
                    color: isSelected ? Colors.indigo.shade900 : Colors.grey.shade700,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  // ============================================================
  // TAB 1: PUBLIC LEARNING
  // ============================================================

  Widget _buildPublicLearningView() {
    if (_isLoadingContent) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: CircularProgressIndicator(),
        ),
      );
    }

    if (_contentError != null) {
      return Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: Colors.red.shade50,
          borderRadius: BorderRadius.circular(12),
        ),
        child: Column(
          children: [
            Text(_contentError!, style: TextStyle(color: Colors.red.shade700, fontSize: 13)),
            const SizedBox(height: 8),
            TextButton(
              onPressed: () => _loadPublicContent(),
              child: const Text('Retry'),
            ),
          ],
        ),
      );
    }

    final hasItems = _publicProblems.isNotEmpty || _publicQuizzes.isNotEmpty;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Search bar
        TextField(
          controller: _searchController,
          decoration: InputDecoration(
            hintText: 'Search public algorithms & quizzes...',
            prefixIcon: const Icon(Icons.search_rounded, size: 20),
            suffixIcon: _searchController.text.isNotEmpty
                ? IconButton(
                    icon: const Icon(Icons.clear_rounded, size: 18),
                    onPressed: () {
                      _searchController.clear();
                      _loadPublicContent();
                    },
                  )
                : null,
            isDense: true,
            border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
          ),
          onSubmitted: (val) => _loadPublicContent(val.trim()),
        ),
        const SizedBox(height: 14),

        if (!hasItems)
          Container(
            padding: const EdgeInsets.all(24),
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: Colors.grey.shade200),
            ),
            child: Column(
              children: [
                Icon(Icons.auto_stories_rounded, size: 36, color: Colors.grey.shade400),
                const SizedBox(height: 8),
                Text(
                  'No public content found',
                  style: TextStyle(fontWeight: FontWeight.bold, color: Colors.grey.shade700),
                ),
                const SizedBox(height: 4),
                Text(
                  'Check back soon as faculty members publish challenges!',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 12, color: Colors.grey.shade500),
                ),
              ],
            ),
          )
        else ...[
          // Public Problems
          if (_publicProblems.isNotEmpty) ...[
            Row(
              children: [
                Icon(Icons.code_rounded, size: 18, color: Colors.purple.shade700),
                const SizedBox(width: 6),
                const Text(
                  'Community Problems',
                  style: TextStyle(fontSize: 14, fontWeight: FontWeight.bold),
                ),
              ],
            ),
            const SizedBox(height: 8),
            ...List.generate(_publicProblems.length, (idx) {
              final p = _publicProblems[idx];
              final id = p['id']?.toString() ?? '';
              final title = p['title']?.toString() ?? 'Untitled Problem';
              final desc = p['description']?.toString() ?? '';
              final teacherName = p['teacher_name']?.toString() ?? 'Educator';
              final instName = p['institution_name']?.toString();

              return Card(
                margin: const EdgeInsets.only(bottom: 10),
                elevation: 0,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                  side: BorderSide(color: Colors.grey.shade200),
                ),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  title,
                                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  'By $teacherName ${instName != null ? '• $instName' : ''}',
                                  style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
                                ),
                              ],
                            ),
                          ),
                          IconButton(
                            icon: Icon(Icons.flag_outlined, size: 18, color: Colors.grey.shade400),
                            tooltip: 'Report Content',
                            onPressed: () => ReportDialog.show(
                              context,
                              targetType: 'PROBLEM',
                              targetId: id,
                              targetTitle: title,
                            ),
                          ),
                        ],
                      ),
                      if (desc.isNotEmpty) ...[
                        const SizedBox(height: 6),
                        Text(
                          desc,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade700, height: 1.3),
                        ),
                      ],
                      const SizedBox(height: 10),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.end,
                        children: [
                          FilledButton.icon(
                            onPressed: () {
                              context.push('${AppRoutes.problems}/custom/$id');
                            },
                            style: FilledButton.styleFrom(
                              backgroundColor: Colors.purple.shade700,
                              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                              minimumSize: Size.zero,
                              tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                            ),
                            icon: const Icon(Icons.play_arrow_rounded, size: 16),
                            label: const Text('Solve Challenge', style: TextStyle(fontSize: 12)),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              );
            }),
          ],

          const SizedBox(height: 14),

          // Public Quizzes
          if (_publicQuizzes.isNotEmpty) ...[
            Row(
              children: [
                Icon(Icons.quiz_rounded, size: 18, color: Colors.amber.shade800),
                const SizedBox(width: 6),
                const Text(
                  'Community Quizzes',
                  style: TextStyle(fontSize: 14, fontWeight: FontWeight.bold),
                ),
              ],
            ),
            const SizedBox(height: 8),
            ...List.generate(_publicQuizzes.length, (idx) {
              final q = _publicQuizzes[idx];
              final id = q['id']?.toString() ?? '';
              final title = q['title']?.toString() ?? 'Untitled Quiz';
              final teacherName = q['teacher_name']?.toString() ?? 'Educator';
              final qCount = q['question_count'] ?? 0;

              return Card(
                margin: const EdgeInsets.only(bottom: 10),
                elevation: 0,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                  side: BorderSide(color: Colors.amber.shade200),
                ),
                color: Colors.amber.shade50.withOpacity(0.5),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(8),
                        decoration: BoxDecoration(
                          color: Colors.amber.shade100,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Icon(Icons.flash_on_rounded, color: Colors.amber.shade900, size: 20),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(title, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
                            Text(
                              '$qCount Questions • By $teacherName',
                              style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
                            ),
                          ],
                        ),
                      ),
                      IconButton(
                        icon: Icon(Icons.flag_outlined, size: 18, color: Colors.grey.shade400),
                        tooltip: 'Report Quiz',
                        onPressed: () => ReportDialog.show(
                          context,
                          targetType: 'QUIZ',
                          targetId: id,
                          targetTitle: title,
                        ),
                      ),
                      FilledButton(
                        onPressed: () => context.push(AppRoutes.quizzes),
                        style: FilledButton.styleFrom(
                          backgroundColor: Colors.amber.shade800,
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                          minimumSize: Size.zero,
                          tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                        ),
                        child: const Text('Play', style: TextStyle(fontSize: 12)),
                      ),
                    ],
                  ),
                ),
              );
            }),
          ],
        ],
      ],
    );
  }

  // ============================================================
  // TAB 2: UNIVERSITY NETWORK
  // ============================================================

  Widget _buildUniversityNetworkView() {
    if (_isLoadingInstitutions) {
      return const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator()));
    }

    if (_instError != null) {
      return Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: Colors.red.shade50, borderRadius: BorderRadius.circular(12)),
        child: Column(
          children: [
            Text(_instError!, style: TextStyle(color: Colors.red.shade700, fontSize: 13)),
            const SizedBox(height: 8),
            TextButton(onPressed: _loadInstitutions, child: const Text('Retry')),
          ],
        ),
      );
    }

    if (_institutions.isEmpty) {
      return Container(
        padding: const EdgeInsets.all(24),
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: Colors.grey.shade200),
        ),
        child: Text(
          'No partner institutions found yet.',
          style: TextStyle(color: Colors.grey.shade600, fontSize: 13),
        ),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'Connect with your college to access campus cohorts and exclusive educator content:',
          style: TextStyle(fontSize: 12, color: Color(0xFF64748B)),
        ),
        const SizedBox(height: 10),
        ...List.generate(_institutions.length, (idx) {
          final inst = _institutions[idx];
          final id = inst['id']?.toString() ?? '';
          final name = inst['name']?.toString() ?? 'University';
          final depts = (inst['departments'] as List?)?.length ?? 0;
          final isVerified = inst['is_verified'] == true;

          return Card(
            margin: const EdgeInsets.only(bottom: 10),
            elevation: 0,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(12),
              side: BorderSide(color: Colors.grey.shade200),
            ),
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: Colors.indigo.shade50,
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Icon(Icons.school_rounded, color: Colors.indigo.shade700, size: 24),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Flexible(
                              child: Text(
                                name,
                                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                            if (isVerified) ...[
                              const SizedBox(width: 4),
                              Icon(Icons.verified_rounded, size: 16, color: Colors.blue.shade600),
                            ],
                          ],
                        ),
                        const SizedBox(height: 2),
                        Text(
                          '$depts Departments',
                          style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  OutlinedButton.icon(
                    onPressed: () => _verifyEmailModal(id, name),
                    style: OutlinedButton.styleFrom(
                      foregroundColor: Colors.indigo.shade700,
                      side: BorderSide(color: Colors.indigo.shade300),
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                      minimumSize: Size.zero,
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                    ),
                    icon: const Icon(Icons.verified_outlined, size: 14),
                    label: const Text('Verify Email', style: TextStyle(fontSize: 12)),
                  ),
                ],
              ),
            ),
          );
        }),
      ],
    );
  }

  // ============================================================
  // TAB 3: MY TEAMS
  // ============================================================

  Widget _buildTeamsView() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Join Team by Code Row
        Row(
          children: [
            Expanded(
              child: TextField(
                controller: _joinCodeController,
                textCapitalization: TextCapitalization.characters,
                maxLength: 6,
                decoration: InputDecoration(
                  hintText: 'Enter 6-char Team Code...',
                  counterText: '',
                  isDense: true,
                  border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                ),
              ),
            ),
            const SizedBox(width: 8),
            FilledButton(
              onPressed: _isJoiningTeam ? null : _joinTeamByCode,
              style: FilledButton.styleFrom(
                backgroundColor: Colors.indigo.shade700,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
              ),
              child: _isJoiningTeam
                  ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
                  : const Text('Join Team'),
            ),
          ],
        ),
        const SizedBox(height: 14),

        if (_isLoadingTeams)
          const Center(child: Padding(padding: EdgeInsets.all(24), child: CircularProgressIndicator()))
        else if (_teamsError != null)
          Text(_teamsError!, style: TextStyle(color: Colors.red.shade700, fontSize: 13))
        else if (_joinedTeams.isEmpty)
          Container(
            padding: const EdgeInsets.all(20),
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(16),
              border: Border.all(color: Colors.grey.shade200),
            ),
            child: Column(
              children: [
                Icon(Icons.groups_outlined, size: 36, color: Colors.grey.shade400),
                const SizedBox(height: 8),
                Text(
                  'No teams joined yet',
                  style: TextStyle(fontWeight: FontWeight.bold, color: Colors.grey.shade700),
                ),
                const SizedBox(height: 4),
                Text(
                  'Ask your professor for a team code or explore public campus cohorts!',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 12, color: Colors.grey.shade500),
                ),
              ],
            ),
          )
        else
          ...List.generate(_joinedTeams.length, (idx) {
            final t = _joinedTeams[idx];
            final name = t['name']?.toString() ?? 'Team';
            final desc = t['description']?.toString() ?? '';
            final faculty = t['teacher_name']?.toString() ?? 'Faculty';
            final vis = t['visibility']?.toString() ?? 'PRIVATE';

            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              elevation: 0,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(12),
                side: BorderSide(color: Colors.grey.shade200),
              ),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            name,
                            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                          ),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: vis == 'PUBLIC' ? Colors.green.shade50 : Colors.indigo.shade50,
                            borderRadius: BorderRadius.circular(6),
                          ),
                          child: Text(
                            vis,
                            style: TextStyle(
                              fontSize: 10,
                              fontWeight: FontWeight.bold,
                              color: vis == 'PUBLIC' ? Colors.green.shade800 : Colors.indigo.shade800,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Led by $faculty',
                      style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                    ),
                    if (desc.isNotEmpty) ...[
                      const SizedBox(height: 6),
                      Text(
                        desc,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                      ),
                    ],
                  ],
                ),
              ),
            );
          }),
      ],
    );
  }
}
