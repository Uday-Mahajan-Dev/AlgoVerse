import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../../../../core/network/api_client.dart';
import '../../../../core/storage/token_storage.dart';

class FacultyTeamDetailPage extends StatefulWidget {
  final String teamId;

  const FacultyTeamDetailPage({super.key, required this.teamId});

  @override
  State<FacultyTeamDetailPage> createState() => _FacultyTeamDetailPageState();
}

class _FacultyTeamDetailPageState extends State<FacultyTeamDetailPage>
    with SingleTickerProviderStateMixin {
  late TabController _tabController;
  bool _isLoading = true;
  String? _error;
  Map<String, dynamic>? _team;

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 4, vsync: this);
    _tabController.addListener(() {
      if (mounted) setState(() {});
    });
    _loadTeam();
  }

  @override
  void dispose() {
    _tabController.dispose();
    super.dispose();
  }

  Future<void> _loadTeam() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final token = await TokenStorage.getAccessToken();
      if (token == null || token.isEmpty) {
        throw Exception('Authentication required');
      }

      final data = await ApiClient.getTeamDetail(
        teamId: widget.teamId,
        accessToken: token,
      );

      if (mounted) {
        setState(() {
          _team = data;
          _isLoading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString().replaceAll('Exception: ', '');
          _isLoading = false;
        });
      }
    }
  }

  Future<void> _toggleAcceptingRequests(bool value) async {
    try {
      final token = await TokenStorage.getAccessToken();
      await ApiClient.updateTeam(
        teamId: widget.teamId,
        acceptingRequests: value,
        accessToken: token,
      );
      _loadTeam();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(e.toString().replaceAll('Exception: ', '')),
            backgroundColor: Colors.red,
          ),
        );
      }
    }
  }

  Future<void> _confirmRegenerateCode() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Regenerate Class Code?'),
        content: const Text(
          'A new 6-character code will be created. The old code will immediately stop working.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            style: FilledButton.styleFrom(backgroundColor: Colors.purple),
            child: const Text('Regenerate'),
          ),
        ],
      ),
    );

    if (confirmed == true) {
      try {
        final token = await TokenStorage.getAccessToken();
        await ApiClient.regenerateTeamCode(
          teamId: widget.teamId,
          accessToken: token,
        );
        _loadTeam();
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text('New class code generated!'),
              backgroundColor: Colors.green,
            ),
          );
        }
      } catch (e) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(e.toString().replaceAll('Exception: ', '')),
              backgroundColor: Colors.red,
            ),
          );
        }
      }
    }
  }

  Future<void> _confirmArchiveTeam() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Archive Team?'),
        content: const Text(
          'Archiving this team will deactivate it. Students will no longer be able to join. Existing members can still view history.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            style: FilledButton.styleFrom(backgroundColor: Colors.red),
            child: const Text('Archive Team'),
          ),
        ],
      ),
    );

    if (confirmed == true) {
      try {
        final token = await TokenStorage.getAccessToken();
        await ApiClient.archiveTeam(
          teamId: widget.teamId,
          accessToken: token,
        );
        _loadTeam();
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('Team archived.')),
          );
        }
      } catch (e) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(e.toString().replaceAll('Exception: ', '')),
              backgroundColor: Colors.red,
            ),
          );
        }
      }
    }
  }

  Future<void> _removeMember(String studentId, String studentName) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Remove Member?'),
        content: Text('Are you sure you want to remove $studentName from this team?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            style: FilledButton.styleFrom(backgroundColor: Colors.red),
            child: const Text('Remove'),
          ),
        ],
      ),
    );

    if (confirmed == true) {
      try {
        final token = await TokenStorage.getAccessToken();
        await ApiClient.removeTeamMember(
          teamId: widget.teamId,
          studentId: studentId,
          accessToken: token,
        );
        _loadTeam();
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text('$studentName removed from team.')),
          );
        }
      } catch (e) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(e.toString().replaceAll('Exception: ', '')),
              backgroundColor: Colors.red,
            ),
          );
        }
      }
    }
  }

  Future<void> _approveRequest(String requestId) async {
    try {
      final token = await TokenStorage.getAccessToken();
      await ApiClient.approveTeamJoinRequest(
        teamId: widget.teamId,
        requestId: requestId,
        accessToken: token,
      );
      _loadTeam();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Join request approved!'),
            backgroundColor: Colors.green,
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(e.toString().replaceAll('Exception: ', '')),
            backgroundColor: Colors.red,
          ),
        );
      }
    }
  }

  Future<void> _rejectRequest(String requestId) async {
    try {
      final token = await TokenStorage.getAccessToken();
      await ApiClient.rejectTeamJoinRequest(
        teamId: widget.teamId,
        requestId: requestId,
        accessToken: token,
      );
      _loadTeam();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Join request rejected.')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(e.toString().replaceAll('Exception: ', '')),
            backgroundColor: Colors.red,
          ),
        );
      }
    }
  }

  void _showNewAnnouncementDialog() {
    final titleCtrl = TextEditingController();
    final msgCtrl = TextEditingController();
    bool isSubmitting = false;
    String? localError;

    showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: const Text('New Announcement'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (localError != null)
                  Container(
                    padding: const EdgeInsets.all(8),
                    margin: const EdgeInsets.only(bottom: 12),
                    decoration: BoxDecoration(
                      color: Colors.red.shade50,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      localError!,
                      style: TextStyle(fontSize: 12, color: Colors.red.shade800),
                    ),
                  ),
                TextField(
                  controller: titleCtrl,
                  maxLength: 80,
                  decoration: InputDecoration(
                    labelText: 'Title *',
                    hintText: 'e.g. Lab Session Moved to Room 302',
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: msgCtrl,
                  maxLength: 1000,
                  maxLines: 4,
                  decoration: InputDecoration(
                    labelText: 'Message *',
                    hintText: 'Provide details for your students...',
                    border: OutlineInputBorder(
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  'Note: Active team members receive an instant in-app notification. Limit 20 per day.',
                  style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: isSubmitting
                  ? null
                  : () async {
                      final t = titleCtrl.text.trim();
                      final m = msgCtrl.text.trim();
                      if (t.isEmpty || m.isEmpty) {
                        setDialogState(() {
                          localError = 'Title and message cannot be empty.';
                        });
                        return;
                      }
                      setDialogState(() {
                        isSubmitting = true;
                        localError = null;
                      });
                      try {
                        final token = await TokenStorage.getAccessToken();
                        await ApiClient.postTeamAnnouncement(
                          teamId: widget.teamId,
                          title: t,
                          message: m,
                          accessToken: token,
                        );
                        if (mounted && context.mounted) {
                          Navigator.of(ctx).pop();
                          _loadTeam();
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(
                              content: Text('Announcement posted!'),
                              backgroundColor: Colors.green,
                            ),
                          );
                        }
                      } catch (err) {
                        setDialogState(() {
                          localError = err.toString().replaceAll('Exception: ', '');
                          isSubmitting = false;
                        });
                      }
                    },
              style: FilledButton.styleFrom(backgroundColor: Colors.purple),
              child: isSubmitting
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: Colors.white,
                      ),
                    )
                  : const Text('Post Announcement'),
            ),
          ],
        ),
      ),
    );
  }

  void _showEditSettingsDialog() {
    final nameCtrl = TextEditingController(text: _team?['name'] ?? '');
    final descCtrl =
        TextEditingController(text: _team?['description'] ?? '');
    final subjCtrl = TextEditingController(text: _team?['subject'] ?? '');
    final capCtrl =
        TextEditingController(text: '${_team?['capacity'] ?? 100}');
    final isPrivate = _team?['visibility'] == 'PRIVATE';
    bool isSaving = false;
    String? localError;

    showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: const Text('Edit Team Settings'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (localError != null)
                  Container(
                    padding: const EdgeInsets.all(8),
                    margin: const EdgeInsets.only(bottom: 12),
                    decoration: BoxDecoration(
                      color: Colors.red.shade50,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      localError!,
                      style: TextStyle(fontSize: 12, color: Colors.red.shade800),
                    ),
                  ),
                TextField(
                  controller: nameCtrl,
                  decoration: const InputDecoration(labelText: 'Team Name *'),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: subjCtrl,
                  decoration: const InputDecoration(labelText: 'Subject'),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: descCtrl,
                  maxLines: 2,
                  decoration: const InputDecoration(labelText: 'Description'),
                ),
                if (isPrivate) ...[
                  const SizedBox(height: 12),
                  TextField(
                    controller: capCtrl,
                    keyboardType: TextInputType.number,
                    decoration:
                        const InputDecoration(labelText: 'Capacity (10-500)'),
                  ),
                ],
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: isSaving
                  ? null
                  : () async {
                      final n = nameCtrl.text.trim();
                      if (n.length < 3 || n.length > 60) {
                        setDialogState(() {
                          localError =
                              'Name must be between 3 and 60 characters.';
                        });
                        return;
                      }
                      int? cap;
                      if (isPrivate) {
                        cap = int.tryParse(capCtrl.text.trim());
                        if (cap == null || cap < 10 || cap > 500) {
                          setDialogState(() {
                            localError =
                                'Capacity must be between 10 and 500.';
                          });
                          return;
                        }
                      }
                      setDialogState(() {
                        isSaving = true;
                        localError = null;
                      });
                      try {
                        final token = await TokenStorage.getAccessToken();
                        await ApiClient.updateTeam(
                          teamId: widget.teamId,
                          name: n,
                          subject: subjCtrl.text.trim(),
                          description: descCtrl.text.trim(),
                          capacity: cap,
                          accessToken: token,
                        );
                        if (mounted && context.mounted) {
                          Navigator.of(ctx).pop();
                          _loadTeam();
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(
                              content: Text('Settings updated!'),
                              backgroundColor: Colors.green,
                            ),
                          );
                        }
                      } catch (err) {
                        setDialogState(() {
                          localError =
                              err.toString().replaceAll('Exception: ', '');
                          isSaving = false;
                        });
                      }
                    },
              child: const Text('Save Changes'),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return Scaffold(
        appBar: AppBar(title: const Text('Team Details')),
        body: const Center(child: CircularProgressIndicator()),
      );
    }

    if (_error != null || _team == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Team Details')),
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.error_outline_rounded,
                  size: 48, color: Colors.red),
              const SizedBox(height: 12),
              Text(_error ?? 'Unable to load team details.'),
              const SizedBox(height: 12),
              FilledButton(onPressed: _loadTeam, child: const Text('Retry')),
            ],
          ),
        ),
      );
    }

    final team = _team!;
    final isPrivate = team['visibility'] == 'PRIVATE';
    final isActive = team['is_active'] == true;
    final isAccepting = team['accepting_requests'] == true;
    final classCode = team['class_code'] as String? ?? '';
    final members = (team['members'] as List<dynamic>? ?? []);
    final pendingRequests =
        (team['pending_requests'] as List<dynamic>? ?? []);
    final announcements =
        (team['announcements'] as List<dynamic>? ?? []);

    return Scaffold(
      appBar: AppBar(
        title: Text(
          team['name'] ?? 'Team',
          overflow: TextOverflow.ellipsis,
          style: const TextStyle(fontWeight: FontWeight.bold),
        ),
        bottom: TabBar(
          controller: _tabController,
          isScrollable: true,
          tabAlignment: TabAlignment.start,
          labelColor: Colors.purple.shade700,
          unselectedLabelColor: Colors.grey.shade600,
          indicatorColor: Colors.purple.shade700,
          tabs: [
            Tab(text: 'Members (${members.length})'),
            if (isPrivate)
              Tab(text: 'Requests (${pendingRequests.length})')
            else
              const Tab(text: 'Requests (0)'),
            Tab(text: 'Announcements (${announcements.length})'),
            const Tab(text: 'Settings'),
          ],
        ),
      ),
      floatingActionButton: _tabController.index == 2
          ? FloatingActionButton.extended(
              onPressed: _showNewAnnouncementDialog,
              backgroundColor: Colors.purple.shade700,
              icon: const Icon(Icons.campaign_rounded, color: Colors.white),
              label: const Text(
                'New Announcement',
                style: TextStyle(color: Colors.white),
              ),
            )
          : null,
      body: Column(
        children: [
          // Header Card
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            decoration: BoxDecoration(
              color: Colors.white,
              border: Border(bottom: BorderSide(color: Colors.grey.shade200)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Wrap(
                        spacing: 8,
                        runSpacing: 4,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          Container(
                            padding: const EdgeInsets.symmetric(
                                horizontal: 8, vertical: 3),
                            decoration: BoxDecoration(
                              color: isPrivate
                                  ? Colors.purple.shade50
                                  : Colors.teal.shade50,
                              borderRadius: BorderRadius.circular(6),
                              border: Border.all(
                                color: isPrivate
                                    ? Colors.purple.shade200
                                    : Colors.teal.shade200,
                              ),
                            ),
                            child: Text(
                              isPrivate ? 'PRIVATE' : 'PUBLIC',
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.bold,
                                color: isPrivate
                                    ? Colors.purple.shade800
                                    : Colors.teal.shade800,
                              ),
                            ),
                          ),
                          Container(
                            padding: const EdgeInsets.symmetric(
                                horizontal: 8, vertical: 3),
                            decoration: BoxDecoration(
                              color: isActive
                                  ? Colors.green.shade50
                                  : Colors.red.shade50,
                              borderRadius: BorderRadius.circular(6),
                              border: Border.all(
                                color: isActive
                                    ? Colors.green.shade200
                                    : Colors.red.shade200,
                              ),
                            ),
                            child: Text(
                              isActive ? 'ACTIVE' : 'ARCHIVED',
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.bold,
                                color: isActive
                                    ? Colors.green.shade800
                                    : Colors.red.shade800,
                              ),
                            ),
                          ),
                          if (team['subject'] != null &&
                              team['subject'].toString().isNotEmpty)
                            Text(
                              team['subject'].toString(),
                              style: TextStyle(
                                fontSize: 13,
                                color: Colors.grey.shade700,
                                fontWeight: FontWeight.w500,
                              ),
                            ),
                        ],
                      ),
                    ),
                  ],
                ),
                if (team['description'] != null &&
                    team['description'].toString().isNotEmpty) ...[
                  const SizedBox(height: 6),
                  Text(
                    team['description'].toString(),
                    style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                  ),
                ],
                if (isPrivate) ...[
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.symmetric(
                        horizontal: 12, vertical: 8),
                    decoration: BoxDecoration(
                      color: Colors.purple.shade50,
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: Colors.purple.shade200),
                    ),
                    child: Wrap(
                      alignment: WrapAlignment.spaceBetween,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      spacing: 8,
                      runSpacing: 4,
                      children: [
                        Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.vpn_key_rounded,
                                color: Colors.purple, size: 18),
                            const SizedBox(width: 8),
                            const Text(
                              'Class Code: ',
                              style: TextStyle(
                                  fontSize: 12, fontWeight: FontWeight.w600),
                            ),
                            InkWell(
                              onTap: () {
                                Clipboard.setData(ClipboardData(text: classCode));
                                ScaffoldMessenger.of(context).showSnackBar(
                                  const SnackBar(
                                    content: Text('Class code copied!'),
                                    duration: Duration(seconds: 1),
                                  ),
                                );
                              },
                              child: Container(
                                padding: const EdgeInsets.symmetric(
                                    horizontal: 8, vertical: 2),
                                decoration: BoxDecoration(
                                  color: Colors.purple.shade700,
                                  borderRadius: BorderRadius.circular(6),
                                ),
                                child: Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Text(
                                      classCode,
                                      style: const TextStyle(
                                        fontSize: 13,
                                        fontWeight: FontWeight.bold,
                                        color: Colors.white,
                                        letterSpacing: 1.2,
                                      ),
                                    ),
                                    const SizedBox(width: 4),
                                    const Icon(Icons.copy_rounded,
                                        size: 13, color: Colors.white70),
                                  ],
                                ),
                              ),
                            ),
                          ],
                        ),
                        IconButton(
                          padding: EdgeInsets.zero,
                          constraints: const BoxConstraints(),
                          icon: const Icon(Icons.refresh_rounded, size: 18),
                          tooltip: 'Regenerate Code',
                          onPressed: _confirmRegenerateCode,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 8),
                  Row(
                    children: [
                      const Text(
                        'Accepting Requests',
                        style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
                      ),
                      const Spacer(),
                      Switch(
                        value: isAccepting,
                        activeThumbColor: Colors.purple.shade700,
                        onChanged: _toggleAcceptingRequests,
                      ),
                    ],
                  ),
                ],
              ],
            ),
          ),

          // Tab Content
          Expanded(
            child: TabBarView(
              controller: _tabController,
              children: [
                // 1. Members Tab
                _buildMembersTab(members),
                // 2. Requests Tab
                _buildRequestsTab(isPrivate, pendingRequests),
                // 3. Announcements Tab
                _buildAnnouncementsTab(announcements),
                // 4. Settings Tab
                _buildSettingsTab(team, isPrivate, isActive),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildMembersTab(List<dynamic> members) {
    if (members.isEmpty) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.group_off_rounded, size: 48, color: Colors.grey.shade400),
            const SizedBox(height: 12),
            Text(
              'No members in this team yet.',
              style: TextStyle(color: Colors.grey.shade600),
            ),
          ],
        ),
      );
    }

    return ListView.separated(
      padding: const EdgeInsets.all(16),
      itemCount: members.length,
      separatorBuilder: (_, index) => const SizedBox(height: 8),
      itemBuilder: (ctx, idx) {
        final m = members[idx];
        final sName = m['student_name'] ?? 'Student';
        final sEmail = m['student_email'] ?? '';
        final joinedAt = m['joined_at']?.toString().split('T').first ?? '';

        return Card(
          elevation: 0,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
            side: BorderSide(color: Colors.grey.shade200),
          ),
          child: ListTile(
            leading: CircleAvatar(
              backgroundColor: Colors.purple.shade100,
              child: Text(
                sName.isNotEmpty ? sName[0].toUpperCase() : 'S',
                style: TextStyle(
                  fontWeight: FontWeight.bold,
                  color: Colors.purple.shade800,
                ),
              ),
            ),
            title: Text(
              sName,
              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
            ),
            subtitle: Text(
              '$sEmail • Joined $joinedAt',
              style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
            ),
            trailing: IconButton(
              icon: Icon(Icons.person_remove_outlined,
                  color: Colors.red.shade400, size: 20),
              tooltip: 'Remove Member',
              onPressed: () => _removeMember(m['student_id'], sName),
            ),
          ),
        );
      },
    );
  }

  Widget _buildRequestsTab(bool isPrivate, List<dynamic> requests) {
    if (!isPrivate) {
      return const Center(
        child: Text(
          'Public teams do not have join requests.',
          style: TextStyle(color: Colors.grey),
        ),
      );
    }

    if (requests.isEmpty) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.inbox_rounded, size: 48, color: Colors.grey.shade400),
            const SizedBox(height: 12),
            Text(
              'No pending join requests.',
              style: TextStyle(color: Colors.grey.shade600),
            ),
          ],
        ),
      );
    }

    return ListView.separated(
      padding: const EdgeInsets.all(16),
      itemCount: requests.length,
      separatorBuilder: (_, index) => const SizedBox(height: 10),
      itemBuilder: (ctx, idx) {
        final r = requests[idx];
        final sName = r['student_name'] ?? 'Student';
        final sEmail = r['student_email'] ?? '';
        final msg = r['message'] as String?;
        final reqId = r['request_id']?.toString() ?? '';

        return Card(
          elevation: 0,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
            side: BorderSide(color: Colors.purple.shade100),
          ),
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    CircleAvatar(
                      radius: 16,
                      backgroundColor: Colors.purple.shade100,
                      child: Text(
                        sName.isNotEmpty ? sName[0].toUpperCase() : 'S',
                        style: TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.bold,
                          color: Colors.purple.shade800,
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            sName,
                            style: const TextStyle(
                              fontWeight: FontWeight.bold,
                              fontSize: 14,
                            ),
                          ),
                          Text(
                            sEmail,
                            style: TextStyle(
                              fontSize: 11,
                              color: Colors.grey.shade600,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
                if (msg != null && msg.isNotEmpty) ...[
                  const SizedBox(height: 10),
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: Colors.grey.shade50,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      msg,
                      style: TextStyle(
                        fontSize: 12,
                        fontStyle: FontStyle.italic,
                        color: Colors.grey.shade800,
                      ),
                    ),
                  ),
                ],
                const SizedBox(height: 12),
                Row(
                  mainAxisAlignment: MainAxisAlignment.end,
                  children: [
                    OutlinedButton(
                      onPressed: () => _rejectRequest(reqId),
                      style: OutlinedButton.styleFrom(
                        foregroundColor: Colors.red.shade700,
                        side: BorderSide(color: Colors.red.shade300),
                        padding: const EdgeInsets.symmetric(horizontal: 14),
                        visualDensity: VisualDensity.compact,
                      ),
                      child: const Text('Reject'),
                    ),
                    const SizedBox(width: 8),
                    FilledButton(
                      onPressed: () => _approveRequest(reqId),
                      style: FilledButton.styleFrom(
                        backgroundColor: Colors.green.shade700,
                        padding: const EdgeInsets.symmetric(horizontal: 14),
                        visualDensity: VisualDensity.compact,
                      ),
                      child: const Text('Approve'),
                    ),
                  ],
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildAnnouncementsTab(List<dynamic> announcements) {
    if (announcements.isEmpty) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.campaign_outlined,
                size: 48, color: Colors.grey.shade400),
            const SizedBox(height: 12),
            Text(
              'No announcements posted yet.',
              style: TextStyle(color: Colors.grey.shade600),
            ),
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: _showNewAnnouncementDialog,
              style: FilledButton.styleFrom(backgroundColor: Colors.purple),
              icon: const Icon(Icons.add, size: 18),
              label: const Text('Post First Announcement'),
            ),
          ],
        ),
      );
    }

    return ListView.separated(
      padding: const EdgeInsets.all(16),
      itemCount: announcements.length,
      separatorBuilder: (_, index) => const SizedBox(height: 12),
      itemBuilder: (ctx, idx) {
        final a = announcements[idx];
        final title = a['title'] ?? 'Announcement';
        final message = a['message'] ?? '';
        final date = a['created_at']?.toString().split('T').first ?? '';

        return Card(
          elevation: 0,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(14),
            side: BorderSide(color: Colors.grey.shade200),
          ),
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(6),
                      decoration: BoxDecoration(
                        color: Colors.purple.shade100,
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: const Icon(Icons.campaign_rounded,
                          color: Colors.purple, size: 18),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        title,
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.bold,
                          color: Color(0xFF0F172A),
                        ),
                      ),
                    ),
                    Text(
                      date,
                      style: TextStyle(
                          fontSize: 11, color: Colors.grey.shade500),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Text(
                  message,
                  style: TextStyle(
                    fontSize: 13,
                    color: Colors.grey.shade800,
                    height: 1.4,
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildSettingsTab(
      Map<String, dynamic> team, bool isPrivate, bool isActive) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Card(
            elevation: 0,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(12),
              side: BorderSide(color: Colors.grey.shade200),
            ),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Team Configuration',
                    style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                      color: Color(0xFF0F172A),
                    ),
                  ),
                  const SizedBox(height: 12),
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Team Name'),
                    subtitle: Text(team['name'] ?? ''),
                  ),
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Subject'),
                    subtitle: Text(team['subject'] ?? 'Not set'),
                  ),
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: const Text('Description'),
                    subtitle: Text(team['description'] ?? 'Not set'),
                  ),
                  if (isPrivate)
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Capacity'),
                      subtitle: Text('${team['capacity'] ?? 100} students'),
                    ),
                  const SizedBox(height: 10),
                  OutlinedButton.icon(
                    onPressed: _showEditSettingsDialog,
                    icon: const Icon(Icons.edit_outlined, size: 18),
                    label: const Text('Edit Details'),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),
          if (isActive)
            Card(
              elevation: 0,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(12),
                side: BorderSide(color: Colors.red.shade200),
              ),
              color: Colors.red.shade50,
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Danger Zone',
                      style: TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                        color: Colors.red.shade900,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'Archiving this team prevents any new join requests or activity. This can be viewed in read-only mode.',
                      style: TextStyle(
                          fontSize: 12, color: Colors.red.shade800),
                    ),
                    const SizedBox(height: 12),
                    FilledButton.icon(
                      onPressed: _confirmArchiveTeam,
                      style: FilledButton.styleFrom(
                        backgroundColor: Colors.red.shade700,
                      ),
                      icon: const Icon(Icons.archive_outlined, size: 18),
                      label: const Text('Archive Team'),
                    ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}
