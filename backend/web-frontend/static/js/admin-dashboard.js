(() => {
  const qs = (s, ctx = document) => ctx.querySelector(s);
  const qsa = (s, ctx = document) => Array.from(ctx.querySelectorAll(s));

  // Sidebar active on scroll
  const navItems = qsa('.sidebar-nav__item[data-section]');
  const sections = navItems.map(a => document.getElementById(a.dataset.section)).filter(Boolean);
  const setActive = (id) => {
    navItems.forEach(a => {
      const on = a.dataset.section === id;
      a.classList.toggle('sidebar-nav__item--active', on);
      if (on) a.setAttribute('aria-current', 'location'); else a.removeAttribute('aria-current');
    });
  };
  const onScroll = () => {
    let current = sections[0]?.id;
    sections.forEach(sec => { if (sec.getBoundingClientRect().top <= 160) current = sec.id; });
    if (current) setActive(current);
  };
  window.addEventListener('scroll', onScroll, { passive: true });
  navItems.forEach(a => a.addEventListener('click', (e) => {
    e.preventDefault();
    const id = a.dataset.section;
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    history.replaceState(null, '', '#' + id);
    setActive(id);
  }));
  // Scroll buttons
  qsa('[data-scroll-to]').forEach(btn => btn.addEventListener('click', () => {
    const id = btn.dataset.scrollTo;
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    history.replaceState(null, '', '#' + id);
    setActive(id);
  }));

  // Global search (filters visible cards/rows by text)
  const globalSearch = qs('#globalSearch');
  const norm = (v) => (v || '').toString().toLowerCase();
  function applyGlobalSearch() {
    const term = norm(globalSearch?.value).trim();
    // verify cards
    qsa('.verify-card').forEach(card => {
      const hay = ['name','type','city','email'].map(k => norm(card.dataset[k])).join(' ');
      card.style.display = !term || hay.includes(term) ? '' : 'none';
    });
    // review rows
    qsa('.review-row').forEach(row => {
      const hay = [row.dataset.title, row.dataset.organizer, row.dataset.location, row.dataset.category].map(norm).join(' ');
      const matchSearch = !term || hay.includes(term);
      row.dataset.matchSearch = matchSearch ? '1' : '0';
    });
    applyReviewTab();
    // all publications
    qsa('.all-publications-row').forEach(r => {
      const hay = norm(r.dataset.allpubTitle) + ' ' + norm(r.dataset.allpubOrganizer);
      r.style.display = !term || hay.includes(term) ? '' : 'none';
    });
    // accounts
    qsa('.accounts-row').forEach(r => {
      const hay = norm(r.dataset.accountName) + ' ' + norm(r.dataset.accountCity);
      r.dataset.matchSearch = !term || hay.includes(term) ? '1' : '0';
    });
    applyAccountFilters();
  }
  globalSearch?.addEventListener('input', applyGlobalSearch);

  // Organizers to verify filters
  const orgType = qs('#orgTypeFilter');
  const orgSearch = qs('#orgSearch');
  const orgSort = qs('#orgSort');
  function applyOrgFilters() {
    const type = orgType?.value || 'all';
    const term = norm(orgSearch?.value).trim();
    const cards = qsa('.verify-card');
    cards.forEach(card => {
      const matchType = type === 'all' || card.dataset.type === type;
      const hay = ['name','type','city','email'].map(k => norm(card.dataset[k])).join(' ');
      const matchTerm = !term || hay.includes(term);
      // global search already applied; combine
      const globalTerm = norm(globalSearch?.value).trim();
      const matchGlobal = !globalTerm || hay.includes(globalTerm);
      card.style.display = (matchType && matchTerm && matchGlobal) ? '' : 'none';
    });
    // sort (visual reorder)
    const container = qs('#verifyCards');
    if (!container) return;
    const visible = cards.filter(c => c.style.display !== 'none');
    const sorted = visible.slice().sort((a,b) => {
      if (orgSort?.value === 'name') return (a.dataset.name||'').localeCompare(b.dataset.name||'');
      if (orgSort?.value === 'oldest') return 0; // original order kept; demo
      return 0;
    });
    if (orgSort?.value === 'name') sorted.forEach(c => container.appendChild(c));
  }
  orgType?.addEventListener('change', applyOrgFilters);
  orgSearch?.addEventListener('input', applyOrgFilters);
  orgSort?.addEventListener('change', applyOrgFilters);

  // Review tabs
  const reviewTabs = qsa('[data-review-tab]');
  let activeReviewTab = 'All';
  function applyReviewTab() {
    const term = norm(globalSearch?.value).trim();
    let any = false;
    qsa('.review-row').forEach(row => {
      const cat = row.dataset.category || '';
      const matchTab = activeReviewTab === 'All' || (cat + 's') === activeReviewTab || (cat === 'Hackathon' && activeReviewTab === 'Hackathons') || (cat === 'Scholarship' && activeReviewTab === 'Scholarships') || (cat === 'Event' && activeReviewTab === 'Events') || (cat === 'Club' && activeReviewTab === 'Clubs');
      const hay = [row.dataset.title, row.dataset.organizer, row.dataset.location, cat].map(norm).join(' ');
      const matchSearch = !term || hay.includes(term);
      const show = matchTab && matchSearch;
      row.style.display = show ? '' : 'none';
      if (show) any = true;
    });
    const caption = qs('#reviewCaption');
    if (caption) caption.textContent = activeReviewTab === 'All' ? 'All categories' : activeReviewTab;
    let empty = qs('#reviewEmptyDynamic');
    if (!any) {
      if (!empty) {
        empty = document.createElement('div');
        empty.className = 'empty-state';
        empty.id = 'reviewEmptyDynamic';
        empty.textContent = 'No publications match this category.';
        qs('#reviewTableBody')?.appendChild(empty);
      }
      empty.style.display = '';
    } else if (empty) {
      empty.style.display = 'none';
    }
  }
  reviewTabs.forEach(tab => tab.addEventListener('click', () => {
    activeReviewTab = tab.dataset.reviewTab;
    reviewTabs.forEach(t => {
      const on = t === tab;
      t.classList.toggle('review-tab--active', on);
      t.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    applyReviewTab();
  }));

  // Detail modal
  const detailModal = qs('#detailModal');
  const detailTitle = qs('#detailModalTitle');
  const detailList = qs('#detailModalList');
  function openDetail(title, fields) {
    detailTitle.textContent = title;
    detailList.innerHTML = '';
    fields.forEach(([label, value]) => {
      const wrap = document.createElement('div');
      wrap.className = 'modal-detail-pair';
      const dt = document.createElement('dt'); dt.textContent = label;
      const dd = document.createElement('dd'); dd.textContent = value || '-';
      wrap.append(dt, dd);
      detailList.appendChild(wrap);
    });
    detailModal.hidden = false;
  }
  function closeDetail() { detailModal.hidden = true; }
  qs('#detailModalClose')?.addEventListener('click', closeDetail);
  qs('#detailModalOk')?.addEventListener('click', closeDetail);
  detailModal?.addEventListener('click', (e) => { if (e.target === detailModal) closeDetail(); });

  // Reject modal
  const rejectModal = qs('#rejectModal');
  const rejectTitle = qs('#rejectModalTitle');
  const rejectTargetName = qs('#rejectTargetName');
  const rejectReason = qs('#rejectReason');
  const rejectConfirm = qs('#rejectConfirm');
  let pendingReject = null;
  function openReject(kind, id, name, rowEl) {
    pendingReject = { kind, id, name, rowEl };
    rejectTitle.textContent = `Reject ${kind}`;
    rejectTargetName.textContent = name;
    rejectReason.value = '';
    rejectConfirm.disabled = true;
    rejectModal.hidden = false;
    rejectReason.focus();
  }
  function closeReject() { rejectModal.hidden = true; pendingReject = null; }
  rejectReason?.addEventListener('input', () => { rejectConfirm.disabled = !rejectReason.value.trim(); });
  qs('#rejectModalClose')?.addEventListener('click', closeReject);
  qs('#rejectCancel')?.addEventListener('click', closeReject);
  rejectModal?.addEventListener('click', (e) => { if (e.target === rejectModal) closeReject(); });
  rejectConfirm?.addEventListener('click', () => {
    if (!pendingReject || !rejectReason.value.trim()) return;
    const { kind, rowEl, name } = pendingReject;
    if (kind === 'publication') return postAction('events/' + pendingReject.id + '/reject/', rejectReason.value.trim());
    if (kind === 'organizer') return postAction('organizers/' + pendingReject.id + '/reject/', rejectReason.value.trim());
    if (rowEl) rowEl.remove();
    addActivity(`${name} was rejected.`, kind === 'organizer' ? 'medal' : 'book', kind === 'organizer' ? 'mint' : 'blue');
    if (kind === 'organizer') bumpCount('kpiPendingOrgs', -1);
    if (kind === 'publication') bumpCount('kpiPendingPubs', -1);
    closeReject();
    applyReviewTab();
  });

  function bumpCount(id, delta) {
    const el = document.getElementById(id);
    if (!el) return;
    const n = parseInt(el.textContent, 10) || 0;
    el.textContent = Math.max(0, n + delta);
  }
  function addActivity(text, icon, blob) {
    const list = qs('#activityList');
    if (!list) return;
    const li = document.createElement('li');
    li.className = 'activity-row';
    const colors = {blue:'var(--blob-blue)',yellow:'var(--blob-yellow)',mint:'var(--blob-mint)',purple:'var(--blob-purple)',pink:'var(--blob-pink)'};
    li.innerHTML = `<span class="icon-blob icon-blob--${blob}" style="width:24px;height:24px" aria-hidden="true"><svg class="ui-icon ui-icon--navy" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><use href="#i-${icon}"></use></svg></span><p class="activity-row__text"></p><time class="activity-row__time">Just now</time>`;
    li.querySelector('.activity-row__text').textContent = text;
    list.prepend(li);
  }

  // Action handlers (delegation)
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-action]');
    if (!btn) return;
    const action = btn.dataset.action;
    if (action === 'approve-org') {
      return postAction('organizers/' + btn.dataset.id + '/approve/');
      const card = btn.closest('.verify-card');
      const name = btn.dataset.name;
      card?.remove();
      bumpCount('kpiPendingOrgs', -1);
      bumpCount('kpiVerified', 1);
      addActivity(`${name} was verified.`, 'medal', 'mint');
    } else if (action === 'reject-org') {
      openReject('organizer', btn.dataset.id, btn.dataset.name, btn.closest('.verify-card'));
    } else if (action === 'approve-pub') {
      const row = btn.closest('.review-row');
      const title = btn.dataset.title;
      row?.remove();
      bumpCount('kpiPendingPubs', -1);
      bumpCount('kpiLive', 1);
      addActivity(`${title} was approved and is now live.`, 'book', 'blue');
      applyReviewTab();
    } else if (action === 'reject-pub') {
      openReject('publication', btn.dataset.id, btn.dataset.title, btn.closest('.review-row'));
    } else if (action === 'view-pub') {
      const row = btn.closest('.review-row');
      if (!row) return;
      openDetail(row.dataset.title, [
        ['Organizer', row.dataset.organizer],
        ['Category', row.dataset.category],
        ['Location', row.dataset.location],
        ['Deadline', row.dataset.deadline],
        ['Submitted on', row.dataset.submitted],
        ['Status', row.dataset.status],
      ]);
    } else if (action === 'view-pub-static') {
      openDetail(btn.dataset.title, [
        ['Organizer', btn.dataset.organizer],
        ['Category', btn.dataset.category],
        ['Location', btn.dataset.location],
        ['Deadline', btn.dataset.deadline],
        ['Submitted on', btn.dataset.submitted],
        ['Status', btn.dataset.status],
      ]);
    } else if (action === 'view-org') {
      openDetail(btn.dataset.name, [
        ['Type', btn.dataset.type],
        ['City', btn.dataset.city],
        ['Email', btn.dataset.email],
        ['Submitted on', btn.dataset.submitted],
        ['Status', btn.dataset.status],
      ]);
    } else if (action === 'view-report') {
      openDetail(btn.dataset.title, [
        ['Reported by', btn.dataset.organizer],
        ['Type', 'Publication report'],
        ['Status', 'Open'],
      ]);
    }
  });

  // Accounts filters
  const accountSearch = qs('#accountSearch');
  const accountStatus = qs('#accountStatus');
  const accountSort = qs('#accountSort');
  function applyAccountFilters() {
    const term = norm(accountSearch?.value).trim();
    const status = accountStatus?.value || 'all';
    const globalTerm = norm(globalSearch?.value).trim();
    const rows = qsa('.accounts-row');
    rows.forEach(r => {
      const hay = norm(r.dataset.accountName) + ' ' + norm(r.dataset.accountCity);
      const matchTerm = !term || hay.includes(term);
      const matchGlobal = !globalTerm || hay.includes(globalTerm);
      const matchStatus = status === 'all' || r.dataset.accountStatus === status;
      r.style.display = (matchTerm && matchGlobal && matchStatus) ? '' : 'none';
    });
    if (accountSort?.value === 'name') {
      const body = qs('#accountsBody');
      const sorted = rows.slice().sort((a,b) => (a.dataset.accountName||'').localeCompare(b.dataset.accountName||''));
      sorted.forEach(r => body.appendChild(r));
    }
  }
  accountSearch?.addEventListener('input', applyAccountFilters);
  accountStatus?.addEventListener('change', applyAccountFilters);
  accountSort?.addEventListener('change', applyAccountFilters);

  // Settings
  const toggleManual = qs('#toggleManual');
  toggleManual?.addEventListener('click', () => {
    const on = toggleManual.classList.toggle('settings-toggle--on');
    toggleManual.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
  qsa('[data-review-time]').forEach(btn => btn.addEventListener('click', () => {
    qsa('[data-review-time]').forEach(b => { b.classList.toggle('settings-segment--selected', b === btn); b.setAttribute('aria-checked', b === btn ? 'true' : 'false'); });
  }));
  qs('#saveSettingsBtn')?.addEventListener('click', () => {
    const msg = qs('#settingsSaved');
    if (msg) { msg.hidden = false; setTimeout(() => { msg.hidden = true; }, 1800); }
  });

  // Sign out (demo) - just go to home/login if exists
  qs('#signoutBtn')?.addEventListener('click', () => {
    if (confirm('Sign out?')) window.location.href = '/';
  });

  // initial
  onScroll();
})();

function postAction(path, reason) {
  const form = document.createElement('form');
  form.method = 'post';
  form.action = '/dashboard/' + path;
  const token = document.querySelector('[name=csrfmiddlewaretoken]').value;
  [['csrfmiddlewaretoken', token], ['reason', reason || '']].forEach(([n, v]) => {
    const input = document.createElement('input');
    input.type = 'hidden';
    input.name = n;
    input.value = v;
    form.appendChild(input);
  });
  document.body.appendChild(form);
  form.submit();
}
