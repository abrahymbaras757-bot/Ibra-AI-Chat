(() => {
  const token = document.querySelector('meta[name="csrf-token"]')?.content || '';
  const body = document.querySelector('#usersBody');
  const message = document.querySelector('#adminMessage');
  const search = document.querySelector('#searchUsers');
  const roleFilter = document.querySelector('#filterRole');
  const statusFilter = document.querySelector('#filterStatus');
  const currentUserId = Number(document.body.dataset.userId || document.querySelector('meta[name="admin-user-id"]')?.content || 0);
  let users = [];
  let searchTimer;

  const escapeText = (value) => String(value ?? '');
  const showMessage = (text, kind = 'error') => {
    message.textContent = text;
    message.dataset.kind = kind;
  };
  const dateLabel = (value) => {
    if (!value) return 'لم يسجل الدخول';
    const date = new Date(value.replace(' ', 'T') + 'Z');
    return Number.isNaN(date.getTime()) ? value : date.toLocaleString('ar');
  };
  const request = async (url, options = {}) => {
    const response = await fetch(url, {
      credentials: 'same-origin',
      ...options,
      headers: { ...(options.headers || {}), ...(options.method && options.method !== 'GET' ? { 'X-CSRFToken': token } : {}) }
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || 'تعذر تنفيذ الطلب.');
    return data;
  };

  async function loadStats() {
    const stats = await request('/api/admin/stats');
    document.querySelector('#statUsers').textContent = stats.total_users;
    document.querySelector('#statActive').textContent = stats.active_users;
    document.querySelector('#statInactive').textContent = stats.inactive_users;
    document.querySelector('#statConversations').textContent = stats.total_conversations;
    document.querySelector('#statMessages').textContent = stats.total_messages;
  }

  function createCell(text, className = '') {
    const td = document.createElement('td');
    td.textContent = escapeText(text);
    if (className) td.className = className;
    return td;
  }

  function renderUsers() {
    body.replaceChildren();
    document.querySelector('#usersCount').textContent = `${users.length} حساب`;
    if (!users.length) {
      const tr = document.createElement('tr');
      const td = createCell('لا توجد حسابات تطابق البحث.', 'table-empty');
      td.colSpan = 6;
      tr.append(td);
      body.append(tr);
      return;
    }

    for (const user of users) {
      const tr = document.createElement('tr');
      const identity = document.createElement('td');
      identity.className = 'user-identity';
      const name = document.createElement('strong');
      name.textContent = user.username;
      const email = document.createElement('span');
      email.textContent = user.email || 'لا يوجد بريد إلكتروني';
      identity.append(name, email);
      tr.append(identity);
      tr.append(createCell(user.role === 'admin' ? 'مسؤول' : 'مستخدم'));

      const status = document.createElement('td');
      const statusPill = document.createElement('span');
      statusPill.className = `status-pill ${user.is_active ? 'is-active' : 'is-inactive'}`;
      statusPill.textContent = user.is_active ? 'نشط' : 'معطل';
      status.append(statusPill);
      tr.append(status);
      tr.append(createCell(user.conversation_count));
      tr.append(createCell(dateLabel(user.last_login_at), 'last-login-cell'));

      const actions = document.createElement('td');
      actions.className = 'admin-actions';
      const toggle = document.createElement('button');
      toggle.type = 'button';
      toggle.className = `btn btn-small ${user.is_active ? 'btn-ghost' : 'btn-primary'}`;
      toggle.textContent = user.is_active ? 'تعطيل' : 'تفعيل';
      toggle.disabled = user.id === currentUserId;
      toggle.title = user.id === currentUserId ? 'لا يمكنك تعطيل حسابك الحالي' : '';
      toggle.addEventListener('click', async () => {
        toggle.disabled = true;
        try {
          await request(`/api/admin/users/${user.id}`, {
            method: 'PATCH', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ is_active: !user.is_active })
          });
          showMessage(`تم تحديث حالة الحساب ${user.username}.`, 'success');
          await reload();
        } catch (error) { showMessage(error.message); toggle.disabled = false; }
      });

      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'btn btn-small btn-danger';
      remove.textContent = 'حذف';
      remove.disabled = user.id === currentUserId;
      remove.title = user.id === currentUserId ? 'لا يمكنك حذف حسابك الحالي' : 'حذف الحساب وبياناته';
      remove.addEventListener('click', async () => {
        const accepted = window.confirm(`هل أنت متأكد من حذف حساب «${user.username}»؟\nسيتم حذف جميع محادثاته ورسائله ومرفقاته وذاكرته نهائياً.`);
        if (!accepted) return;
        remove.disabled = true;
        try {
          await request(`/api/admin/users/${user.id}`, { method: 'DELETE' });
          showMessage(`تم حذف حساب ${user.username} وبياناته المرتبطة.`, 'success');
          await reload();
        } catch (error) { showMessage(error.message); remove.disabled = false; }
      });
      actions.append(toggle, remove);
      tr.append(actions);
      body.append(tr);
    }
  }

  async function loadUsers() {
    body.innerHTML = '<tr><td colspan="6" class="table-empty">جاري تحميل الحسابات...</td></tr>';
    const params = new URLSearchParams({ q: search.value.trim(), role: roleFilter.value, status: statusFilter.value });
    users = await request(`/api/admin/users?${params.toString()}`);
    renderUsers();
  }

  async function reload() {
    try {
      await Promise.all([loadStats(), loadUsers()]);
    } catch (error) {
      showMessage(error.message);
      body.innerHTML = '<tr><td colspan="6" class="table-empty">تعذر تحميل البيانات. حدّث الصفحة وحاول مجدداً.</td></tr>';
    }
  }

  search.addEventListener('input', () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadUsers, 250);
  });
  roleFilter.addEventListener('change', loadUsers);
  statusFilter.addEventListener('change', loadUsers);
  document.querySelector('#refreshUsers').addEventListener('click', reload);
  reload();
})();
