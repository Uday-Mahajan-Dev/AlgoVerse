import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../../core/constants/app_routes.dart';
import '../../../../core/constants/dob_constants.dart';
import '../../../../core/network/api_client.dart';
import '../../../../core/storage/token_storage.dart';
import '../../../auth/presentation/providers/auth_provider.dart';
import '../../../institution/presentation/widgets/institution_picker_sheet.dart';
import '../../data/google_birthday_service.dart';

class ProfilePage extends ConsumerStatefulWidget {
  const ProfilePage({super.key});

  @override
  ConsumerState<ProfilePage> createState() => _ProfilePageState();
}

class _ProfilePageState extends ConsumerState<ProfilePage> {
  bool _isLoading = true;
  bool _isLoggingOut = false;
  String? _errorMessage;
  bool _isAuthError = false;
  Map<String, dynamic>? _userData;
  List<dynamic> _badges = [];
  Map<String, dynamic>? _educatorApplication;
  Map<String, dynamic>? _userInstitution;
  bool _isImportingGoogleDob = false;

  @override
  void initState() {
    super.initState();
    _loadProfileAndBadges();
  }

  Future<void> _loadProfileAndBadges() async {
    setState(() {
      _isLoading = true;
      _errorMessage = null;
      _isAuthError = false;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      if (token == null || token.isEmpty) {
        if (mounted) {
          setState(() {
            _errorMessage = 'You are not logged in. Please sign in to view your profile.';
            _isAuthError = true;
            _isLoading = false;
          });
        }
        return;
      }

      final data = await ApiClient.me(token);
      List<dynamic> badges = [];
      try {
        badges = await ApiClient.getMyBadges(token);
      } catch (_) {
        badges = [];
      }

      Map<String, dynamic>? appData;
      try {
        appData = await ApiClient.getMyEducatorApplication(accessToken: token);
      } catch (_) {
        appData = null;
      }

      Map<String, dynamic>? instData;
      try {
        instData = await ApiClient.getUserInstitution(accessToken: token);
      } catch (_) {
        instData = null;
      }

      // Re-fetch role and update Riverpod state seamlessly without forcing logout
      ref.read(authNotifierProvider.notifier).refreshCurrentUser();

      if (mounted) {
        setState(() {
          _userData = data;
          _badges = badges;
          _educatorApplication = appData;
          _userInstitution = instData;
          _isLoading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        final errText = e.toString().replaceFirst('Exception: ', '');
        final isAuth = errText.toLowerCase().contains('401') ||
            errText.toLowerCase().contains('unauthorized') ||
            errText.toLowerCase().contains('not authenticated') ||
            errText.toLowerCase().contains('session expired');

        setState(() {
          _errorMessage = isAuth
              ? 'Your session has expired. Please log in again.'
              : errText;
          _isAuthError = isAuth;
          _isLoading = false;
        });
      }
    }
  }

  Future<void> _openUrl(String url) async {
    String formattedUrl = url.trim();
    if (!formattedUrl.startsWith('http://') && !formattedUrl.startsWith('https://')) {
      formattedUrl = 'https://$formattedUrl';
    }
    final uri = Uri.tryParse(formattedUrl);
    if (uri != null) {
      try {
        await launchUrl(uri, mode: LaunchMode.externalApplication);
      } catch (_) {
        if (!mounted) return;
        Clipboard.setData(ClipboardData(text: formattedUrl));
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Link copied to clipboard: $formattedUrl')),
        );
      }
    }
  }

  Future<void> _pickAndSaveDob() async {
    final token = await TokenStorage.getAccessToken();
    if (token == null || !mounted) return;

    final isLocked = _userData?['is_dob_locked'] == true;
    if (isLocked) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Contact admin to change date of birth.'),
          backgroundColor: Colors.orange,
        ),
      );
      return;
    }

    final currentDobStr = _userData?['date_of_birth']?.toString();
    final currentDob = currentDobStr != null ? DateTime.tryParse(currentDobStr) : null;
    final initial = DobConstants.initialPickerDate(currentDob);

    if (!mounted) return;
    final picked = await showDatePicker(
      context: context,
      initialDate: initial,
      firstDate: DobConstants.minBirthDate,
      lastDate: DobConstants.maxBirthDate,
      helpText: 'Select Date of Birth',
    );

    if (picked != null) {
      final y = picked.year.toString().padLeft(4, '0');
      final m = picked.month.toString().padLeft(2, '0');
      final d = picked.day.toString().padLeft(2, '0');
      final dobStr = '$y-$m-$d';

      try {
        await ApiClient.updateProfile(
          accessToken: token,
          dateOfBirth: dobStr,
          dobSource: 'MANUAL',
        );
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Date of birth updated successfully!'),
            backgroundColor: Color(0xFF10B981),
          ),
        );
        _loadProfileAndBadges();
      } catch (e) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(e.toString().replaceAll('Exception: ', '').trim()),
            backgroundColor: Colors.red.shade700,
          ),
        );
      }
    }
  }

  Future<void> _importFromGoogle() async {
    setState(() => _isImportingGoogleDob = true);
    final error = await GoogleBirthdayService.importBirthdayExplicitly();
    if (!mounted) return;
    setState(() => _isImportingGoogleDob = false);

    if (error != null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(error),
          backgroundColor: Colors.orange.shade800,
        ),
      );
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Date of birth imported successfully from Google!'),
          backgroundColor: Color(0xFF10B981),
        ),
      );
      _loadProfileAndBadges();
    }
  }

  Future<void> _cancelEducatorApplication() async {
    final confirm = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Cancel Educator Application'),
        content: const Text(
          'Are you sure you want to cancel your pending educator application? You may submit a new application later.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Keep Application'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Colors.red),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Yes, Cancel'),
          ),
        ],
      ),
    );

    if (confirm != true) return;

    try {
      final token = await TokenStorage.getAccessToken();
      if (token == null) return;
      await ApiClient.cancelMyEducatorApplication(accessToken: token);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Educator application cancelled.'),
          backgroundColor: Colors.blueGrey,
        ),
      );
      _loadProfileAndBadges();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed to cancel: ${e.toString().replaceAll('Exception: ', '')}'),
          backgroundColor: Colors.red.shade700,
        ),
      );
    }
  }

  Future<void> _logout() async {
    if (_isLoggingOut) return;

    setState(() {
      _isLoggingOut = true;
    });

    try {
      await ref.read(authNotifierProvider.notifier).logout(context: context);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Logged out successfully')),
      );
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isLoggingOut = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Unable to logout. Please try again.')),
      );
    }
  }

  Color _getRoleColor(String role) {
    switch (role.toUpperCase()) {
      case 'TEACHER':
        return Colors.purple;
      case 'ADMIN':
        return Colors.amber.shade800;
      case 'STUDENT':
      default:
        return Colors.indigo;
    }
  }

  IconData _getBadgeIcon(String iconKey) {
    switch (iconKey.toLowerCase()) {
      case 'rocket':
        return Icons.rocket_launch_rounded;
      case 'book_open':
        return Icons.menu_book_rounded;
      case 'eye':
        return Icons.visibility_rounded;
      case 'check_circle':
        return Icons.check_circle_rounded;
      case 'flame':
        return Icons.local_fire_department_rounded;
      case 'trophy':
        return Icons.emoji_events_rounded;
      case 'layers':
        return Icons.layers_rounded;
      case 'award':
        return Icons.military_tech_rounded;
      case 'terminal':
        return Icons.terminal_rounded;
      case 'school':
        return Icons.school_rounded;
      case 'users':
        return Icons.groups_rounded;
      case 'clipboard_check':
        return Icons.assignment_turned_in_rounded;
      default:
        return Icons.stars_rounded;
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('My Profile'),
        elevation: 0,
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh_rounded),
            tooltip: 'Refresh Profile',
            onPressed: _loadProfileAndBadges,
          ),
        ],
      ),
      body: SafeArea(
        child: _isLoading
            ? const Center(child: CircularProgressIndicator())
            : _errorMessage != null
                ? Center(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 400),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              _isAuthError
                                  ? Icons.lock_person_rounded
                                  : Icons.error_outline_rounded,
                              size: 56,
                              color: _isAuthError ? Colors.amber.shade800 : Colors.red,
                            ),
                            const SizedBox(height: 16),
                            Text(
                              _isAuthError
                                  ? 'Authentication Required'
                                  : 'Unable to Load Profile',
                              style: theme.textTheme.titleMedium?.copyWith(
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                            const SizedBox(height: 8),
                            Text(
                              _errorMessage!,
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                fontSize: 13,
                                color: Colors.grey.shade700,
                              ),
                            ),
                            const SizedBox(height: 20),
                            if (_isAuthError)
                              SizedBox(
                                width: double.infinity,
                                height: 48,
                                child: FilledButton.icon(
                                  onPressed: () => context.go(AppRoutes.login),
                                  icon: const Icon(Icons.login_rounded),
                                  label: const Text('Go to Login'),
                                ),
                              )
                            else
                              SizedBox(
                                width: double.infinity,
                                height: 48,
                                child: FilledButton.icon(
                                  onPressed: _loadProfileAndBadges,
                                  icon: const Icon(Icons.refresh_rounded),
                                  label: const Text('Retry'),
                                ),
                              ),
                          ],
                        ),
                      ),
                    ),
                  )
                : SingleChildScrollView(
                    padding: const EdgeInsets.all(20),
                    child: Center(
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 680),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,

                          children: [
                            // Pending TA status banner (if applicant)
                            if (_userData?['ta_application_status'] == 'PENDING') ...[
                              _buildPendingTABanner(),
                              const SizedBox(height: 18),
                            ],

                            // Profile Header & Socials
                            _buildProfileHeader(theme),
                            const SizedBox(height: 24),

                            // University / Institution Card
                            _buildInstitutionCard(theme),
                            const SizedBox(height: 24),

                            // Achievements & Badges Section
                            _buildBadgesSection(theme),
                            const SizedBox(height: 24),

                            // Educator / Class Code Section
                            _buildEducatorSection(theme),
                            const SizedBox(height: 24),

                            // Logout Button
                            _buildLogoutButton(),
                            const SizedBox(height: 16),
                          ],
                        ),
                      ),
                    ),
                  ),
      ),
    );
  }

  Widget _buildPendingTABanner() {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.amber.shade50,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: Colors.amber.shade300),
      ),
      child: Row(
        children: [
          Icon(Icons.hourglass_top_rounded, color: Colors.amber.shade900, size: 28),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'TA Application Pending Approval',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 14,
                    color: const Color(0xFF78350F),
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  'Your Teaching Assistant application is currently under review by your supervising professor.',
                  style: TextStyle(fontSize: 12, color: Colors.amber.shade900),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildProfileHeader(ThemeData theme) {
    final username = _userData?['username']?.toString() ?? 'User';
    final firstName = _userData?['first_name']?.toString() ?? '';
    final lastName = _userData?['last_name']?.toString() ?? '';
    final fullName = ('$firstName $lastName').trim().isNotEmpty
        ? ('$firstName $lastName').trim()
        : username;
    final email = _userData?['email']?.toString() ?? '';
    final roleName = _userData?['role_name']?.toString() ?? 'STUDENT';
    final roleColor = _getRoleColor(roleName);
    final bio = _userData?['bio']?.toString();
    final instagramUrl = _userData?['instagram_url']?.toString();
    final linkedinUrl = _userData?['linkedin_url']?.toString();
    final country = _userData?['country']?.toString();

    final dob = _userData?['date_of_birth']?.toString();
    final dobSource = _userData?['dob_source']?.toString();
    final isDobLocked = _userData?['is_dob_locked'] == true;
    final parsedDob = dob != null ? DateTime.tryParse(dob) : null;
    final age = DobConstants.computeAge(parsedDob);

    final authProviders = (_userData?['auth_providers'] as List<dynamic>?)
            ?.map((e) => e.toString().toLowerCase())
            .toList() ??
        [];
    final isGoogleUser = authProviders.any((p) => p.contains('google')) ||
        email.toLowerCase().endsWith('@gmail.com') ||
        dobSource == 'GOOGLE';

    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(24),
        side: BorderSide(color: Colors.grey.shade300),
      ),
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const SizedBox(width: 40),
                CircleAvatar(
                  radius: 46,
                  backgroundColor: roleColor.withValues(alpha: 0.15),
                  child: Text(
                    fullName.isNotEmpty ? fullName[0].toUpperCase() : 'U',
                    style: TextStyle(
                      fontSize: 38,
                      fontWeight: FontWeight.bold,
                      color: roleColor,
                    ),
                  ),
                ),
                IconButton.filledTonal(
                  onPressed: () async {
                    final res = await context.push(AppRoutes.editProfile, extra: _userData);
                    if (res == true) {
                      _loadProfileAndBadges();
                    }
                  },
                  icon: const Icon(Icons.edit_outlined, size: 18),
                  tooltip: 'Edit Profile',
                ),
              ],
            ),
            const SizedBox(height: 16),
            Text(
              fullName,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(
                fontSize: 22,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              '@$username',
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontSize: 14,
                color: Colors.grey.shade600,
                fontFamily: 'monospace',
              ),
            ),
            const SizedBox(height: 4),
            Text(
              email,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontSize: 13,
                color: Colors.grey.shade600,
              ),
            ),
            if (country != null && country.isNotEmpty) ...[
              const SizedBox(height: 4),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(Icons.location_on_outlined, size: 14, color: Colors.grey.shade600),
                  const SizedBox(width: 4),
                  Text(
                    country,
                    style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                  ),
                ],
              ),
            ],
            const SizedBox(height: 14),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
              decoration: BoxDecoration(
                color: roleColor.withValues(alpha: 0.1),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: roleColor.withValues(alpha: 0.3)),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(
                    roleName.toUpperCase() == 'TEACHER'
                        ? Icons.school_rounded
                        : Icons.person_rounded,
                    size: 16,
                    color: roleColor,
                  ),
                  const SizedBox(width: 6),
                  Text(
                    'ROLE: ${roleName.toUpperCase()}',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.bold,
                      letterSpacing: 0.8,
                      color: roleColor,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 10),

            // Date of Birth Row
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
              decoration: BoxDecoration(
                color: Colors.grey.shade50,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: Colors.grey.shade200),
              ),
              child: Wrap(
                crossAxisAlignment: WrapCrossAlignment.center,
                alignment: WrapAlignment.center,
                spacing: 8,
                runSpacing: 6,
                children: [
                  Icon(
                    isDobLocked ? Icons.lock_outline_rounded : Icons.cake_outlined,
                    size: 16,
                    color: isDobLocked ? Colors.amber.shade800 : Colors.indigo,
                  ),
                  if (dob != null && dob.isNotEmpty) ...[
                    Text(
                      'DOB: $dob${age != null ? " ($age yrs)" : ""}',
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: Colors.grey.shade800,
                      ),
                    ),
                    if (dobSource == 'GOOGLE') ...[
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
                        decoration: BoxDecoration(
                          color: Colors.blue.shade50,
                          borderRadius: BorderRadius.circular(4),
                          border: Border.all(color: Colors.blue.shade200),
                        ),
                        child: const Text('Google', style: TextStyle(fontSize: 10, color: Colors.blue, fontWeight: FontWeight.bold)),
                      ),
                    ],
                    if (isDobLocked)
                      const Tooltip(
                        message: 'Contact admin to change',
                        child: Icon(Icons.lock_rounded, size: 14, color: Colors.amber),
                      )
                    else
                      InkWell(
                        onTap: _pickAndSaveDob,
                        borderRadius: BorderRadius.circular(8),
                        child: const Padding(
                          padding: EdgeInsets.all(2),
                          child: Icon(Icons.edit_outlined, size: 14, color: Colors.indigo),
                        ),
                      ),
                  ] else ...[
                    InkWell(
                      onTap: _pickAndSaveDob,
                      borderRadius: BorderRadius.circular(8),
                      child: const Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(
                            'Add date of birth',
                            style: TextStyle(fontSize: 12, color: Colors.indigo, fontWeight: FontWeight.bold),
                          ),
                          SizedBox(width: 4),
                          Icon(Icons.add_circle_outline_rounded, size: 14, color: Colors.indigo),
                        ],
                      ),
                    ),
                  ],
                  if (isGoogleUser) ...[
                    InkWell(
                      onTap: _isImportingGoogleDob ? null : _importFromGoogle,
                      borderRadius: BorderRadius.circular(6),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 3),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(6),
                          border: Border.all(color: Colors.grey.shade300),
                        ),
                        child: _isImportingGoogleDob
                            ? const SizedBox(width: 12, height: 12, child: CircularProgressIndicator(strokeWidth: 2))
                            : const Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Icon(Icons.sync_rounded, size: 12, color: Colors.blue),
                                  SizedBox(width: 4),
                                  Text('Import from Google', style: TextStyle(fontSize: 10, fontWeight: FontWeight.bold, color: Colors.blue)),
                                ],
                              ),
                      ),
                    ),
                  ],
                ],
              ),
            ),
            if (bio != null && bio.isNotEmpty) ...[
              const SizedBox(height: 16),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(14),
                decoration: BoxDecoration(
                  color: Colors.grey.shade50,
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(color: Colors.grey.shade200),
                ),
                child: Text(
                  bio,
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 13, color: Colors.grey.shade800, height: 1.4),
                ),
              ),
            ],
            if ((instagramUrl != null && instagramUrl.isNotEmpty) ||
                (linkedinUrl != null && linkedinUrl.isNotEmpty)) ...[
              const SizedBox(height: 16),
              Wrap(
                spacing: 12,
                runSpacing: 8,
                alignment: WrapAlignment.center,
                children: [
                  if (instagramUrl != null && instagramUrl.isNotEmpty)
                    ActionChip(
                      avatar: const Icon(Icons.camera_alt_outlined, size: 16, color: Colors.pink),
                      label: const Text('Instagram', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold)),
                      backgroundColor: Colors.pink.shade50,
                      side: BorderSide(color: Colors.pink.shade200),
                      onPressed: () => _openUrl(instagramUrl),
                    ),
                  if (linkedinUrl != null && linkedinUrl.isNotEmpty)
                    ActionChip(
                      avatar: const Icon(Icons.business_center_outlined, size: 16, color: Colors.blue),
                      label: const Text('LinkedIn', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold)),
                      backgroundColor: Colors.blue.shade50,
                      side: BorderSide(color: Colors.blue.shade200),
                      onPressed: () => _openUrl(linkedinUrl),
                    ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildBadgesSection(ThemeData theme) {
    final earnedCount = _badges.where((b) => b['is_earned'] == true).length;
    final totalCount = _badges.isNotEmpty ? _badges.length : 12;

    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(24),
        side: BorderSide(color: Colors.grey.shade300),
      ),
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(
                    color: Colors.amber.shade50,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Icon(Icons.military_tech_rounded, color: Colors.amber.shade800),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Achievement Badges',
                        style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                      ),
                      Text(
                        'Earn badges as you conquer problems, streaks, and courses',
                        style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                      ),
                    ],
                  ),
                ),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(
                    color: Colors.amber.shade100,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    '$earnedCount / $totalCount',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.bold,
                      color: Colors.amber.shade900,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 18),
            if (_badges.isEmpty)
              const Center(
                child: Padding(
                  padding: EdgeInsets.all(16),
                  child: Text('Loading achievement badges...', style: TextStyle(color: Colors.grey)),
                ),
              )
            else
              GridView.builder(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
                  maxCrossAxisExtent: 220,
                  mainAxisSpacing: 12,
                  crossAxisSpacing: 12,
                  mainAxisExtent: 140,
                ),
                itemCount: _badges.length,
                itemBuilder: (context, i) {
                  final badge = _badges[i];
                  final isEarned = badge['is_earned'] == true;
                  final title = badge['title']?.toString() ?? 'Badge';
                  final desc = badge['description']?.toString() ?? '';
                  final iconKey = badge['icon_key']?.toString() ?? 'star';
                  final icon = _getBadgeIcon(iconKey);

                  return Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: isEarned ? Colors.amber.shade50.withValues(alpha: 0.6) : Colors.grey.shade100,
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(
                        color: isEarned ? Colors.amber.shade300 : Colors.grey.shade300,
                        width: isEarned ? 1.5 : 1,
                      ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            CircleAvatar(
                              radius: 16,
                              backgroundColor: isEarned ? Colors.amber.shade100 : Colors.grey.shade300,
                              child: Icon(
                                icon,
                                size: 18,
                                color: isEarned ? Colors.amber.shade900 : Colors.grey.shade600,
                              ),
                            ),
                            if (isEarned)
                              const Icon(Icons.check_circle_rounded, size: 16, color: Colors.green)
                            else
                              Icon(Icons.lock_outline_rounded, size: 16, color: Colors.grey.shade500),
                          ],
                        ),
                        const Spacer(),
                        Text(
                          title,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.bold,
                            color: isEarned ? const Color(0xFF1E293B) : Colors.grey.shade600,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          desc,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            fontSize: 11,
                            color: isEarned ? Colors.grey.shade700 : Colors.grey.shade500,
                            height: 1.2,
                          ),
                        ),
                      ],
                    ),
                  );
                },
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildEducatorSection(ThemeData theme) {
    final roleName =
        (_userData?['role_name']?.toString() ?? 'STUDENT').toUpperCase();
    final isTeacher = roleName == 'TEACHER';
    final classCode = _userData?['class_code']?.toString();
    final institutionName =
        _userData?['institution_name']?.toString() ?? 'AlgoVerse Faculty';
    final designation = _userData?['designation']?.toString() ?? 'Educator';
    final subjectExpertise = _userData?['subject_expertise']?.toString() ??
        'Data Structures & Algorithms';

    if (isTeacher) {
      return Card(
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(24),
          side: BorderSide(color: Colors.purple.shade200),
        ),
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: Colors.purple.shade50,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.verified_rounded,
                        color: Colors.purple),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Verified $designation',
                          style: const TextStyle(
                              fontSize: 16, fontWeight: FontWeight.bold),
                        ),
                        const Text(
                          'Manage your classroom, track bottlenecks, and assign homework',
                          style: TextStyle(fontSize: 12, color: Colors.grey),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              if (classCode != null && classCode.isNotEmpty) ...[
                Container(
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: Colors.purple.shade50,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: Colors.purple.shade200),
                  ),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'YOUR CLASS JOINING CODE',
                            style: TextStyle(
                              fontSize: 10,
                              fontWeight: FontWeight.bold,
                              letterSpacing: 1,
                              color: Colors.purple.shade800,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            classCode,
                            style: const TextStyle(
                              fontSize: 22,
                              fontWeight: FontWeight.bold,
                              letterSpacing: 2,
                              color: Colors.purple,
                            ),
                          ),
                        ],
                      ),
                      IconButton.filledTonal(
                        onPressed: () {
                          Clipboard.setData(ClipboardData(text: classCode));
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(
                              content: Text('Class Code copied to clipboard!'),
                              duration: Duration(seconds: 2),
                            ),
                          );
                        },
                        icon: const Icon(Icons.copy_rounded, size: 18),
                        tooltip: 'Copy Code',
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 12),
                Text(
                  'Institution: $institutionName • Focus: $subjectExpertise',
                  style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                ),
              ],
            ],
          ),
        ),
      );
    }

    final appStatus = _educatorApplication?['status']?.toString().toUpperCase() ??
        _userData?['educator_application_status']?.toString().toUpperCase();

    if (appStatus == 'APPROVED') {
      return const SizedBox.shrink();
    }

    if (appStatus == 'PENDING') {
      final requestedRole = _educatorApplication?['requested_role']?.toString() ?? 'Educator';
      final inst = _educatorApplication?['institution_name']?.toString() ?? 'Academic Institution';
      final appliedAt = _educatorApplication?['created_at']?.toString();
      final formattedDate = appliedAt != null && appliedAt.length >= 10
          ? appliedAt.substring(0, 10)
          : '';

      final docs = _educatorApplication?['documents'] as List<dynamic>? ?? [];
      final docCount = docs.length;

      return Card(
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(24),
          side: BorderSide(color: Colors.amber.shade300),
        ),
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: Colors.amber.shade50,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Icon(Icons.pending_actions_rounded, color: Colors.amber.shade900),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Application Under Admin Review',
                          style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                        ),
                        Text(
                          'Role: $requestedRole • $inst${formattedDate.isNotEmpty ? " • Applied $formattedDate" : ""}${docCount > 0 ? " • $docCount document${docCount > 1 ? "s" : ""} attached" : ""}',
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              Text(
                'Your educator application is currently being reviewed by an AlgoVerse administrator. Once approved, your role will be upgraded and class features will unlock automatically.',
                style: TextStyle(fontSize: 13, color: Colors.grey.shade700, height: 1.4),
              ),
              const SizedBox(height: 16),
              SizedBox(
                width: double.infinity,
                child: OutlinedButton.icon(
                  onPressed: _cancelEducatorApplication,
                  style: OutlinedButton.styleFrom(
                    foregroundColor: Colors.red.shade700,
                    side: BorderSide(color: Colors.red.shade300),
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(14),
                    ),
                  ),
                  icon: const Icon(Icons.cancel_outlined, size: 18),
                  label: const Text('Cancel Application'),
                ),
              ),
            ],
          ),
        ),
      );
    }

    if (appStatus == 'REJECTED') {
      final adminNote = _educatorApplication?['admin_note']?.toString();
      return Card(
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(24),
          side: BorderSide(color: Colors.red.shade200),
        ),
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: Colors.red.shade50,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.error_outline_rounded, color: Colors.red),
                  ),
                  const SizedBox(width: 12),
                  const Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Application Not Approved',
                          style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Colors.red),
                        ),
                        Text(
                          'Your previous educator application was reviewed and rejected.',
                          style: TextStyle(fontSize: 12, color: Colors.grey),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              if (adminNote != null && adminNote.trim().isNotEmpty) ...[
                const SizedBox(height: 12),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.red.shade50.withValues(alpha: 0.5),
                    borderRadius: BorderRadius.circular(10),
                    border: Border.all(color: Colors.red.shade200),
                  ),
                  child: Text(
                    'Admin feedback: $adminNote',
                    style: TextStyle(fontSize: 13, color: Colors.red.shade900),
                  ),
                ),
              ],
              const SizedBox(height: 16),
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed: () async {
                    await context.push(AppRoutes.becomeEducator);
                    _loadProfileAndBadges();
                  },
                  style: FilledButton.styleFrom(
                    backgroundColor: Colors.indigo,
                    padding: const EdgeInsets.symmetric(vertical: 14),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(14),
                    ),
                  ),
                  icon: const Icon(Icons.refresh_rounded),
                  label: const Text(
                    'Apply Again',
                    style: TextStyle(fontWeight: FontWeight.bold),
                  ),
                ),
              ),
            ],
          ),
        ),
      );
    }

    // Student -> Show "Become an Educator" Card
    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(24),
        side: BorderSide(color: Colors.grey.shade300),
      ),
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(
                    color: Colors.indigo.shade50,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: const Icon(Icons.school_rounded, color: Colors.indigo),
                ),
                const SizedBox(width: 12),
                const Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Become an Educator',
                        style: TextStyle(
                            fontSize: 16, fontWeight: FontWeight.bold),
                      ),
                      Text(
                        'Self-serve onboarding for professors, instructors, and TAs',
                        style: TextStyle(fontSize: 12, color: Colors.grey),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 14),
            Text(
              'Register as an educator to generate your unique Class Joining Code, assign interactive coding homework, and monitor real-time student learning bottlenecks.',
              style: TextStyle(
                  fontSize: 13, color: Colors.grey.shade700, height: 1.4),
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                onPressed: () async {
                  await context.push(AppRoutes.becomeEducator);
                  _loadProfileAndBadges();
                },
                style: FilledButton.styleFrom(
                  backgroundColor: Colors.indigo,
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(14),
                  ),
                ),
                icon: const Icon(Icons.assignment_ind_outlined),
                label: const Text(
                  'Register as Educator (Get Class Code)',
                  style: TextStyle(
                      fontWeight: FontWeight.bold, letterSpacing: 0.5),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildInstitutionCard(ThemeData theme) {
    final inst = _userInstitution;
    final hasInst = inst != null && inst['institution_id'] != null;
    final instName = inst?['institution_name']?.toString() ?? 'Independent Learner';
    final deptName = inst?['department_name']?.toString();
    final deptCode = inst?['department_code']?.toString();
    final verification = inst?['verification']?.toString() ?? 'UNVERIFIED';
    final collegeEmail = inst?['college_email']?.toString();

    Color badgeColor;
    Color badgeTextColor;
    IconData? badgeIcon;
    String badgeLabel;

    switch (verification) {
      case 'ADMIN_VERIFIED':
        badgeColor = Colors.green.shade50;
        badgeTextColor = Colors.green.shade800;
        badgeIcon = Icons.verified_rounded;
        badgeLabel = 'OFFICIALLY VERIFIED';
        break;
      case 'EMAIL_VERIFIED':
        badgeColor = Colors.blue.shade50;
        badgeTextColor = Colors.blue.shade800;
        badgeIcon = Icons.verified_user_rounded;
        badgeLabel = 'EMAIL VERIFIED';
        break;
      case 'UNVERIFIED':
      default:
        badgeColor = Colors.grey.shade100;
        badgeTextColor = Colors.grey.shade700;
        badgeIcon = Icons.help_outline_rounded;
        badgeLabel = 'UNVERIFIED';
        break;
    }

    return Card(
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(20),
        side: BorderSide(color: Colors.grey.shade300),
      ),
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                CircleAvatar(
                  radius: 20,
                  backgroundColor: Colors.indigo.withValues(alpha: 0.1),
                  child: const Icon(Icons.school_rounded, color: Colors.indigo, size: 22),
                ),
                const SizedBox(width: 12),
                const Expanded(
                  child: Text(
                    'My Institution',
                    style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                  ),
                ),
                if (hasInst)
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: badgeColor,
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(color: badgeTextColor.withValues(alpha: 0.3)),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(badgeIcon, size: 14, color: badgeTextColor),
                        const SizedBox(width: 4),
                        Text(
                          badgeLabel,
                          style: TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.bold,
                            color: badgeTextColor,
                            letterSpacing: 0.5,
                          ),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 16),
            if (!hasInst) ...[
              Text(
                'Join your campus network to connect with professors, access private class teams, and participate in college coding challenges.',
                style: TextStyle(fontSize: 13, color: Colors.grey.shade600, height: 1.4),
              ),
              const SizedBox(height: 16),
              FilledButton.icon(
                onPressed: () => _openInstitutionPicker(),
                icon: const Icon(Icons.search_rounded, size: 18),
                label: const Text('Select College / Institution'),
                style: FilledButton.styleFrom(
                  backgroundColor: Colors.indigo,
                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                ),
              ),
            ] else ...[
              Text(
                instName,
                style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
              ),
              if (deptName != null) ...[
                const SizedBox(height: 4),
                Text(
                  'Department: $deptName${deptCode != null ? ' ($deptCode)' : ''}',
                  style: TextStyle(fontSize: 13, color: Colors.grey.shade700),
                ),
              ],
              if (verification == 'UNVERIFIED') ...[
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.amber.shade50,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: Colors.amber.shade200),
                  ),
                  child: Row(
                    children: [
                      Icon(Icons.mark_email_unread_outlined, size: 20, color: Colors.amber.shade900),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          'Verify with your official college email to get the verified campus badge.',
                          style: TextStyle(fontSize: 12, color: Colors.amber.shade900),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 12),
                OutlinedButton.icon(
                  onPressed: () => _openVerifyCollegeEmailDialog(),
                  icon: const Icon(Icons.email_outlined, size: 16),
                  label: const Text('Verify with college email'),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: Colors.indigo,
                    side: const BorderSide(color: Colors.indigo),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                  ),
                ),
              ] else if (collegeEmail != null && collegeEmail.isNotEmpty) ...[
                const SizedBox(height: 6),
                Row(
                  children: [
                    Icon(Icons.check_circle_outline_rounded, size: 14, color: Colors.green.shade700),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Text(
                        'Verified as $collegeEmail',
                        style: TextStyle(fontSize: 12, color: Colors.green.shade800),
                      ),
                    ),
                  ],
                ),
              ],
              const SizedBox(height: 16),
              const Divider(height: 1),
              const SizedBox(height: 12),
              Wrap(
                spacing: 12,
                runSpacing: 8,
                children: [
                  OutlinedButton.icon(
                    onPressed: () => _openInstitutionPicker(),
                    icon: const Icon(Icons.swap_horiz_rounded, size: 16),
                    label: const Text('Change'),
                    style: OutlinedButton.styleFrom(
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                    ),
                  ),
                  TextButton.icon(
                    onPressed: () => _clearInstitution(),
                    icon: const Icon(Icons.close_rounded, size: 16),
                    label: const Text('Leave (Independent Learner)'),
                    style: TextButton.styleFrom(
                      foregroundColor: Colors.grey.shade600,
                    ),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }

  void _openInstitutionPicker() {
    InstitutionPickerSheet.show(
      context,
      currentInstitutionId: _userInstitution?['institution_id']?.toString(),
      currentDepartmentId: _userInstitution?['department_id']?.toString(),
      onSelected: (updated) {
        setState(() {
          _userInstitution = updated;
        });
        _loadProfileAndBadges();
      },
    );
  }

  Future<void> _clearInstitution() async {
    final confirm = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Leave Institution?'),
        content: const Text(
          'You will become an Independent Learner. You can rejoin or select another college anytime.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Colors.red),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Leave'),
          ),
        ],
      ),
    );

    if (confirm != true) return;

    try {
      final token = await TokenStorage.getAccessToken();
      await ApiClient.setUserInstitution(institutionId: null, accessToken: token);
      if (!mounted) return;
      setState(() {
        _userInstitution = null;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Switched to Independent Learner.')),
      );
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Failed: ${e.toString().replaceAll('Exception: ', '')}')),
      );
    }
  }

  Future<void> _openVerifyCollegeEmailDialog() async {
    final emailCtrl = TextEditingController();
    final otpCtrl = TextEditingController();
    bool otpSent = false;
    bool isSubmitting = false;
    String? dialogError;

    await showDialog(
      context: context,
      builder: (dialogCtx) => StatefulBuilder(
        builder: (ctx, setDialogState) {
          return AlertDialog(
            title: Text(otpSent ? 'Enter Verification Code' : 'Verify College Email'),
            content: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 380),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (dialogError != null) ...[
                    Container(
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: Colors.red.shade50,
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Text(
                        dialogError!,
                        style: TextStyle(color: Colors.red.shade800, fontSize: 12),
                      ),
                    ),
                    const SizedBox(height: 12),
                  ],
                  if (!otpSent) ...[
                    Text(
                      'Enter your official student or faculty email assigned by your institution.',
                      style: TextStyle(fontSize: 13, color: Colors.grey.shade600),
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: emailCtrl,
                      keyboardType: TextInputType.emailAddress,
                      decoration: const InputDecoration(
                        labelText: 'College Email Address',
                        hintText: 'e.g. yourname@vit.edu.in',
                        border: OutlineInputBorder(),
                      ),
                    ),
                  ] else ...[
                    Text(
                      'A 6-digit verification code was sent to ${emailCtrl.text.trim()}.',
                      style: TextStyle(fontSize: 13, color: Colors.grey.shade600),
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: otpCtrl,
                      keyboardType: TextInputType.number,
                      maxLength: 6,
                      decoration: const InputDecoration(
                        labelText: '6-digit OTP Code',
                        hintText: '123456',
                        border: OutlineInputBorder(),
                      ),
                    ),
                  ],
                ],
              ),
            ),
            actions: [
              TextButton(
                onPressed: isSubmitting ? null : () => Navigator.of(dialogCtx).pop(),
                child: const Text('Cancel'),
              ),
              FilledButton(
                onPressed: isSubmitting
                    ? null
                    : () async {
                        setDialogState(() {
                          isSubmitting = true;
                          dialogError = null;
                        });

                        try {
                          final token = await TokenStorage.getAccessToken();
                          if (!otpSent) {
                            final email = emailCtrl.text.trim();
                            if (email.isEmpty || !email.contains('@')) {
                              setDialogState(() {
                                dialogError = 'Please enter a valid email address';
                                isSubmitting = false;
                              });
                              return;
                            }
                            await ApiClient.sendCollegeEmailOtp(email: email, accessToken: token);
                            setDialogState(() {
                              otpSent = true;
                              isSubmitting = false;
                            });
                          } else {
                            final otp = otpCtrl.text.trim();
                            if (otp.length != 6) {
                              setDialogState(() {
                                dialogError = 'Please enter the 6-digit code';
                                isSubmitting = false;
                              });
                              return;
                            }
                            final res = await ApiClient.confirmCollegeEmailOtp(
                              email: emailCtrl.text.trim(),
                              otpCode: otp,
                              accessToken: token,
                            );
                            if (mounted && context.mounted) {
                              setState(() {
                                _userInstitution = res;
                              });
                              Navigator.of(dialogCtx).pop();
                              ScaffoldMessenger.of(context).showSnackBar(
                                const SnackBar(
                                  content: Text('College email verified successfully!'),
                                  backgroundColor: Colors.green,
                                ),
                              );
                            }
                          }
                        } catch (e) {
                          setDialogState(() {
                            dialogError = e.toString().replaceAll('Exception: ', '');
                            isSubmitting = false;
                          });
                        }
                      },
                child: isSubmitting
                    ? const SizedBox(
                        height: 16,
                        width: 16,
                        child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                      )
                    : Text(otpSent ? 'Confirm OTP' : 'Send Code'),
              ),
            ],
          );
        },
      ),
    );
  }

  Widget _buildLogoutButton() {
    return OutlinedButton.icon(
      onPressed: _isLoggingOut ? null : _logout,
      style: OutlinedButton.styleFrom(
        foregroundColor: Colors.red.shade700,
        side: BorderSide(color: Colors.red.shade300),
        padding: const EdgeInsets.symmetric(vertical: 14),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
        ),
      ),
      icon: _isLoggingOut
          ? const SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(strokeWidth: 2, color: Colors.red),
            )
          : const Icon(Icons.logout_rounded),
      label: const Text(
        'Logout from AlgoVerse',
        style: TextStyle(fontWeight: FontWeight.bold),
      ),
    );
  }
}
