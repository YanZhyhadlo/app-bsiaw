// Nagłówek musi odpowiadać security.csrf_protect():
//     supplied = request.headers.get("X-CSRF-Token", "")
const CSRF_HEADER = 'X-CSRF-Token';

let csrfToken = null;
let me = null;

// ---------- wspólne ----------
function showMsg(text, isInfo = false) {
  const el = document.getElementById('msg');
  if (!el) return;
  el.textContent = text || '';
  el.className = 'msg' + (isInfo ? ' info' : '');
}

async function api(path, opts = {}, _retried = false) {
  const method = (opts.method || 'GET').toUpperCase();
  const headers = Object.assign({}, opts.headers || {});
  if (csrfToken && method !== 'GET') headers[CSRF_HEADER] = csrfToken;

  let body = opts.body;
  if (body && !(body instanceof FormData) && typeof body !== 'string') {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(body);
  }

  const res = await fetch(path, {
    method, headers, body, credentials: 'same-origin'
  });

  let data = {};
  try { data = await res.json(); } catch (_) {}

  if (res.status === 401 && me) {
    me = null;
    csrfToken = null;
    updateNav();
    throw new Error(data.error || 'Sesja wygasła. Zaloguj się ponownie.');
  }

  if (res.status === 403 && method !== 'GET' && !_retried && path !== '/auth/csrf') {
    try {
      const fresh = await api('/auth/csrf');
      csrfToken = fresh.csrf_token;
      return api(path, opts, true);
    } catch (_) {}
  }

  if (!res.ok) {
    throw new Error(data.error || data.description || `HTTP ${res.status}`);
  }
  return data;
}

function updateNav() {
  const auth = document.getElementById('nav-auth');
  const user = document.getElementById('nav-user');
  if (!auth || !user) return;
  auth.classList.toggle('hidden', !!me);
  user.classList.toggle('hidden', !me);
  if (me) document.getElementById('nav-username').textContent = me.username;
}

async function bootstrap() {
  // CSRF (tworzy sesję jeśli trzeba)
  try {
    const d = await api('/auth/csrf');
    csrfToken = d.csrf_token;
  } catch (_) {}

  // Auth state
  try {
    const d = await api('/users/me');
    me = d.user;
  } catch (_) {
    me = null;
  }
  updateNav();
}

// ---------- strona: home ----------
async function initHome() {
  try {
    const data = await api('/posts');
    const list = document.getElementById('posts-list');
    list.innerHTML = '';
    if (!data.posts || !data.posts.length) {
      list.innerHTML = '<p>Brak postów.</p>';
      return;
    }
    data.posts.forEach(p => {
      const a = document.createElement('a');
      a.className = 'post-item';
      a.href = `/post/${p.id}`;

      const h = document.createElement('h3');
      h.textContent = p.title;
      a.appendChild(h);

      const meta = document.createElement('small');
      meta.className = 'meta';
      meta.textContent = `${p.username || '?'} • ${new Date(p.created_at).toLocaleString()}`;
      a.appendChild(meta);

      list.appendChild(a);
    });
  } catch (e) { showMsg(e.message); }
}

// ---------- strona: login ----------
function initLogin() {
  if (me) { window.location.href = '/'; return; }
  document.getElementById('login-form').onsubmit = async (e) => {
    e.preventDefault();
    try {
      await api('/auth/login', {
        method: 'POST',
        body: {
          username: document.getElementById('login-username').value,
          password: document.getElementById('login-password').value
        }
      });
      window.location.href = '/';
    } catch (err) { showMsg(err.message); }
  };
}

// ---------- strona: register ----------
function initRegister() {
  if (me) { window.location.href = '/'; return; }
  document.getElementById('register-form').onsubmit = async (e) => {
    e.preventDefault();
    const pw = document.getElementById('register-password').value;
    if (pw.length < 8) { showMsg('Hasło musi mieć co najmniej 8 znaków.'); return; }
    try {
      await api('/auth/register', {
        method: 'POST',
        body: {
          username: document.getElementById('register-username').value,
          email: document.getElementById('register-email').value,
          password: pw
        }
      });
      showMsg('Konto utworzone. Za chwilę przekierujemy do logowania...', true);
      setTimeout(() => { window.location.href = '/login'; }, 1500);
    } catch (err) { showMsg(err.message); }
  };
}

// ---------- strona: account ----------
function initAccount() {
  if (!me) { window.location.href = '/login'; return; }

  document.getElementById('username-form').onsubmit = async (e) => {
    e.preventDefault();
    const username = document.getElementById('acct-username').value.trim();
    const current_password = document.getElementById('acct-username-pw').value;
    try {
      const data = await api('/users/me/username', {
        method: 'PUT',
        body: { username, current_password }
      });
      me.username = data.user.username;
      updateNav();
      document.getElementById('acct-username-pw').value = '';
      showMsg('Nazwa użytkownika zmieniona.', true);
    } catch (err) { showMsg(err.message); }
  };

  document.getElementById('password-form').onsubmit = async (e) => {
    e.preventDefault();
    const current_password = document.getElementById('acct-current-pw').value;
    const new_password = document.getElementById('acct-new-pw').value;
    if (new_password.length < 8) {
      showMsg('Nowe hasło musi mieć co najmniej 8 znaków.');
      return;
    }
    try {
      await api('/users/me/password', {
        method: 'PUT',
        body: { current_password, new_password }
      });
      // Backend robi session.clear()
      me = null;
      csrfToken = null;
      updateNav();
      showMsg('Hasło zmienione. Za chwilę przekierujemy do logowania...', true);
      setTimeout(() => { window.location.href = '/login'; }, 2000);
    } catch (err) { showMsg(err.message); }
  };
}

// ---------- strona: post-new ----------
function initPostNew() {
  if (!me) { window.location.href = '/login'; return; }

  document.getElementById('new-post-form').onsubmit = async (e) => {
    e.preventDefault();
    const title = document.getElementById('new-post-title').value.trim();
    const content = document.getElementById('new-post-content').value.trim();
    if (!title || !content) { showMsg('Tytuł i treść są wymagane.'); return; }

    // WC-01 — walidacja po stronie klienta (serwer i tak sprawdza)
    const file = document.getElementById('new-post-image').files[0];
    if (file) {
      if (!file.type.startsWith('image/')) {
        showMsg('Dozwolone są tylko pliki graficzne.');
        return;
      }
      if (file.size > 5 * 1024 * 1024) {
        showMsg('Plik jest zbyt duży (max 5 MB).');
        return;
      }
    }

    const form = new FormData();
    form.append('title', title);
    form.append('content', content);
    if (file) form.append('image', file);

    try {
      const data = await api('/posts', { method: 'POST', body: form });
      window.location.href = `/post/${data.post.id}`;
    } catch (err) { showMsg(err.message); }
  };
}

// ---------- strona: post-detail ----------
async function initPostDetail() {
  const postId = document.body.dataset.postId;
  if (!postId) return;

  let post;
  try {
    const [postData, commentsData] = await Promise.all([
      api(`/posts/${postId}`),
      api(`/posts/${postId}/comments`)
    ]);
    post = postData.post;
    renderPost(post, postId);
    renderComments(commentsData.comments || [], postId);
  } catch (e) {
    showMsg(e.message);
    return;
  }

  if (me) {
    document.getElementById('comment-form-logged').classList.remove('hidden');
    document.getElementById('comment-submit').onclick = async () => {
      const ta = document.getElementById('comment-text');
      const content = ta.value.trim();
      if (!content) return;
      try {
        await api(`/posts/${postId}/comments`, {
          method: 'POST',
          body: { content }
        });
        ta.value = '';
        await reloadComments(postId);
      } catch (e) { showMsg(e.message); }
    };
  } else {
    document.getElementById('comment-form-anon').classList.remove('hidden');
  }
}

async function reloadComments(postId) {
  const data = await api(`/posts/${postId}/comments`);
  renderComments(data.comments || [], postId);
}

function renderPost(post, postId) {
  const container = document.getElementById('post-content');
  container.innerHTML = '';

  const h = document.createElement('h1');
  h.textContent = post.title;
  container.appendChild(h);

  const meta = document.createElement('small');
  meta.className = 'meta';
  meta.textContent = `${post.username || '?'} • ${new Date(post.created_at).toLocaleString()}`;
  container.appendChild(meta);

  const p = document.createElement('p');
  p.textContent = post.content;
  container.appendChild(p);

  if (post.image_key) {
    const img = document.createElement('img');
    img.src = `/uploads/${encodeURIComponent(post.image_key)}`;
    img.alt = 'Zdjęcie postu';
    img.className = 'post-image';
    container.appendChild(img);
  }

  if (me && me.id === post.user_id) {
    const actions = document.createElement('div');
    actions.className = 'actions';

    const editLink = document.createElement('a');
    editLink.href = `/post/${postId}/edit`;
    editLink.className = 'btn';
    editLink.textContent = 'Edytuj';
    actions.appendChild(editLink);

    const delBtn = document.createElement('button');
    delBtn.className = 'small danger';
    delBtn.textContent = 'Usuń post';
    delBtn.onclick = async () => {
      if (!confirm('Usunąć ten post wraz z komentarzami?')) return;
      try {
        await api(`/posts/${postId}`, { method: 'DELETE' });
        window.location.href = '/';
      } catch (e) { showMsg(e.message); }
    };
    actions.appendChild(delBtn);

    container.appendChild(actions);
  }
}

function renderComments(comments, postId) {
  const container = document.getElementById('comments-list');
  container.innerHTML = '';

  const byId = {};
  const roots = [];
  comments.forEach(c => { byId[c.id] = Object.assign({ children: [] }, c); });
  comments.forEach(c => {
    if (c.parent_comment_id && byId[c.parent_comment_id]) {
      byId[c.parent_comment_id].children.push(byId[c.id]);
    } else {
      roots.push(byId[c.id]);
    }
  });

  if (!roots.length) {
    const p = document.createElement('p');
    p.textContent = 'Brak komentarzy.';
    container.appendChild(p);
    return;
  }
  roots.forEach(c => container.appendChild(renderComment(c, postId)));
}

function renderComment(c, postId) {
  const el = document.createElement('div');
  el.className = 'comment';
  el.dataset.commentId = c.id;

  const author = document.createElement('strong');
  author.textContent = c.username || '?';
  el.appendChild(author);

  const date = document.createElement('small');
  date.className = 'meta';
  date.textContent = ' • ' + new Date(c.created_at).toLocaleString();
  el.appendChild(date);

  const textP = document.createElement('p');
  textP.className = 'comment-text';
  textP.textContent = c.content;
  el.appendChild(textP);

  const actions = document.createElement('div');
  actions.className = 'actions';

  if (me) {
    const replyBtn = document.createElement('button');
    replyBtn.className = 'small';
    replyBtn.textContent = 'Odpowiedz';
    replyBtn.onclick = () => showReplyForm(el, postId, c.id);
    actions.appendChild(replyBtn);

    if (me.id === c.user_id) {
      const editBtn = document.createElement('button');
      editBtn.className = 'small';
      editBtn.textContent = 'Edytuj';
      editBtn.onclick = () => showEditForm(el, c);
      actions.appendChild(editBtn);

      const delBtn = document.createElement('button');
      delBtn.className = 'small danger';
      delBtn.textContent = 'Usuń';
      delBtn.onclick = async () => {
        if (!confirm('Usunąć ten komentarz?')) return;
        try {
          await api(`/comments/${c.id}`, { method: 'DELETE' });
          el.remove();
        } catch (e) { showMsg(e.message); }
      };
      actions.appendChild(delBtn);
    }
  }
  el.appendChild(actions);

  if (c.children && c.children.length) {
    const kids = document.createElement('div');
    kids.className = 'comment-children';
    c.children.forEach(child => kids.appendChild(renderComment(child, postId)));
    el.appendChild(kids);
  }
  return el;
}

function showEditForm(commentEl, comment) {
  if (commentEl.querySelector('.inline-edit')) return;

  const form = document.createElement('div');
  form.className = 'inline-edit';

  const ta = document.createElement('textarea');
  ta.value = comment.content;
  form.appendChild(ta);

  const save = document.createElement('button');
  save.className = 'small';
  save.textContent = 'Zapisz';
  save.onclick = async () => {
    const content = ta.value.trim();
    if (!content) return;
    try {
      await api(`/comments/${comment.id}`, {
        method: 'PUT',
        body: { content }
      });
      commentEl.querySelector('.comment-text').textContent = content;
      form.remove();
    } catch (e) { showMsg(e.message); }
  };
  form.appendChild(save);

  const cancel = document.createElement('button');
  cancel.className = 'small';
  cancel.textContent = 'Anuluj';
  cancel.onclick = () => form.remove();
  form.appendChild(cancel);

  commentEl.insertBefore(form, commentEl.querySelector('.actions'));
}

function showReplyForm(commentEl, postId, parentId) {
  if (commentEl.querySelector('.inline-reply')) return;

  const form = document.createElement('div');
  form.className = 'inline-reply';

  const ta = document.createElement('textarea');
  ta.placeholder = 'Twoja odpowiedź...';
  form.appendChild(ta);

  const send = document.createElement('button');
  send.className = 'small';
  send.textContent = 'Wyślij';
  send.onclick = async () => {
    const content = ta.value.trim();
    if (!content) return;
    try {
      await api(`/posts/${postId}/comments`, {
        method: 'POST',
        body: { content, parent_comment_id: parentId }
      });
      await reloadComments(postId);
    } catch (e) { showMsg(e.message); }
  };
  form.appendChild(send);

  const cancel = document.createElement('button');
  cancel.className = 'small';
  cancel.textContent = 'Anuluj';
  cancel.onclick = () => form.remove();
  form.appendChild(cancel);

  commentEl.appendChild(form);
}

// ---------- strona: post-edit ----------
async function initPostEdit() {
  const postId = document.body.dataset.postId;
  if (!me) { window.location.href = '/login'; return; }

  try {
    const data = await api(`/posts/${postId}`);
    const post = data.post;
    if (post.user_id !== me.id) {
      showMsg('Możesz edytować tylko własne posty.');
      return;
    }
    document.getElementById('edit-title').value = post.title;
    document.getElementById('edit-content').value = post.content;
  } catch (e) { showMsg(e.message); return; }

  document.getElementById('edit-form').onsubmit = async (e) => {
    e.preventDefault();
    const title = document.getElementById('edit-title').value.trim();
    const content = document.getElementById('edit-content').value.trim();
    if (!title || !content) { showMsg('Tytuł i treść są wymagane.'); return; }

    try {
      await api(`/posts/${postId}`, {
        method: 'PUT',
        body: { title, content }
      });

      const file = document.getElementById('edit-image').files[0];
      if (file) {
        if (!file.type.startsWith('image/')) {
          showMsg('Dozwolone są tylko pliki graficzne.');
          return;
        }
        if (file.size > 5 * 1024 * 1024) {
          showMsg('Plik jest zbyt duży (max 5 MB).');
          return;
        }
        const form = new FormData();
        form.append('image', file);
        await api(`/posts/${postId}/image`, { method: 'POST', body: form });
      }

      window.location.href = `/post/${postId}`;
    } catch (err) { showMsg(err.message); }
  };
}

// ---------- dispatcher ----------
const PAGES = {
  'home': initHome,
  'login': initLogin,
  'register': initRegister,
  'account': initAccount,
  'post-new': initPostNew,
  'post-detail': initPostDetail,
  'post-edit': initPostEdit,
};

document.addEventListener('DOMContentLoaded', async () => {
  document.getElementById('nav-logout').onclick = async () => {
    try { await api('/auth/logout', { method: 'POST' }); } catch (_) {}
    window.location.href = '/';
  };

  await bootstrap();
  const page = document.body.dataset.page;
  if (PAGES[page]) PAGES[page]();
});
