const API_BASE = localStorage.getItem('dr_api_base') || 'http://127.0.0.1:8000';

const state = {
  domain: '',
  latestSearch: null,
  latestFile: null,
  history: [],
  activeTab: 'outline',
};

const queryInput = document.getElementById('queryInput');
const searchBtn = document.getElementById('searchBtn');
const uploadBtn = document.getElementById('uploadBtn');
const fileInput = document.getElementById('fileInput');
const voiceBtn = document.getElementById('voiceBtn');
const statusBar = document.getElementById('statusBar');
const suggestionBox = document.getElementById('suggestionBox');
const themeToggle = document.getElementById('themeToggle');

function setStatus(text, isSuccess = false) {
  statusBar.textContent = text;
  statusBar.classList.toggle('success', isSuccess);
}

function getMode() {
  const checked = document.querySelector('input[name="mode"]:checked');
  return checked?.value || 'full';
}

function setActiveDomain(btn) {
  document.querySelectorAll('.domain-btn').forEach((node) => node.classList.remove('active'));
  btn.classList.add('active');
  state.domain = btn.dataset.domain || '';
}

function switchTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll('.tab').forEach((node) => {
    node.classList.toggle('active', node.dataset.tab === tabName);
  });
  document.querySelectorAll('.tab-content').forEach((node) => {
    node.classList.toggle('hidden', node.id !== `tab-${tabName}`);
  });
}

function escapeHtml(text) {
  return text
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function renderSearchResult(data) {
  state.latestSearch = data;

  document.getElementById('tab-outline').innerHTML = `
    <h3>研究大纲</h3>
    <ol>${(data.outline || []).map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ol>
    <p class="kv">领域：${escapeHtml(data.query_meta?.domain || 'general')} | 缓存命中：${data.query_meta?.cache_hit ? '是' : '否'}</p>
  `;

  document.getElementById('tab-mindmap').innerHTML = `
    <h3>思维导图（Mermaid）</h3>
    <pre>${escapeHtml(data.mindmap_data || '')}</pre>
  `;

  const warnings = data.query_meta?.warnings || [];
  document.getElementById('tab-detail').innerHTML = `
    <h3>摘要</h3>
    <p>${escapeHtml(data.summary || '')}</p>
    <h4>关键点</h4>
    <ul>${(data.key_points || []).map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>
    <h4>详细分析</h4>
    <ul>
      <li><b>背景：</b>${escapeHtml(data.detailed_analysis?.background || '')}</li>
      <li><b>方法：</b>${escapeHtml(data.detailed_analysis?.methodology || '')}</li>
      <li><b>结果：</b>${escapeHtml(data.detailed_analysis?.results || '')}</li>
      <li><b>结论：</b>${escapeHtml(data.detailed_analysis?.conclusions || '')}</li>
    </ul>
    <h4>追问建议</h4>
    <ul>${(data.follow_up_questions || []).map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>
    <h4>成本估算</h4>
    <p class="kv">input ~${data.cost_meta?.estimated_input_tokens || 0} tokens, output ~${data.cost_meta?.estimated_output_tokens || 0} tokens</p>
    ${warnings.length ? `<h4>提示</h4><ul>${warnings.map((w) => `<li>${escapeHtml(w)}</li>`).join('')}</ul>` : ''}
  `;

  document.getElementById('tab-sources').innerHTML = `
    <h3>来源列表 (${(data.sources || []).length})</h3>
    ${(data.sources || [])
      .map(
        (source) => `
        <div class="source-card">
          <h4>${escapeHtml(source.title || '')}</h4>
          <p class="kv">${escapeHtml((source.authors || []).join(', '))} | ${source.year || 'N/A'} | score=${source.relevance_score ?? 'N/A'}</p>
          <p>${escapeHtml(source.summary || '')}</p>
          <a href="${escapeHtml(source.url || '#')}" target="_blank" rel="noreferrer">查看原文</a>
        </div>
      `,
      )
      .join('') || '<p>暂无来源。</p>'}
  `;

  if (state.activeTab !== 'file') {
    switchTab(state.activeTab);
  }
}

function renderFileResult(data) {
  state.latestFile = data;
  document.getElementById('tab-file').innerHTML = `
    <h3>文件分析结果</h3>
    <p><b>文件：</b>${escapeHtml(data.file_name || '')}</p>
    <p><b>类型：</b>${escapeHtml(data.file_type || '')}</p>
    <p><b>字符数：</b>${data.char_count || 0}</p>
    <p><b>摘要：</b>${escapeHtml(data.summary || '')}</p>
    <h4>关键点</h4>
    <ul>${(data.key_points || []).map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>
    <h4>提取指标</h4>
    <div>${(data.extracted_metrics || []).map((m) => `<span class="metric">${escapeHtml(m)}</span>`).join('') || '无'}</div>
    ${(data.warnings || []).length ? `<h4>解析提示</h4><ul>${data.warnings.map((w) => `<li>${escapeHtml(w)}</li>`).join('')}</ul>` : ''}
  `;
}

async function performSearch() {
  const query = queryInput.value.trim();
  if (!query) {
    setStatus('请输入问题后再搜索。');
    return;
  }

  const mode = getMode();
  const timeRange = document.getElementById('timeRange').value;

  setStatus('正在检索并生成结构化结果...');
  searchBtn.disabled = true;

  const payload = {
    query,
    mode,
    domain: state.domain || null,
    time_range: timeRange,
    source_types: [],
    history: state.history.slice(-4),
  };

  try {
    const response = await fetch(`${API_BASE}/api/search`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();
    renderSearchResult(data);
    state.history.push(query);
    setStatus('搜索完成。可切换标签查看大纲/来源/详细分析。', true);
  } catch (error) {
    console.error(error);
    setStatus(`搜索失败：${error.message}`);
  } finally {
    searchBtn.disabled = false;
  }
}

async function fetchSuggestions() {
  const query = queryInput.value.trim();
  if (!query) {
    suggestionBox.classList.add('hidden');
    suggestionBox.innerHTML = '';
    return;
  }

  try {
    const response = await fetch(`${API_BASE}/api/suggestions?q=${encodeURIComponent(query)}`);
    const data = await response.json();
    const suggestions = data.suggestions || [];
    if (!suggestions.length) {
      suggestionBox.classList.add('hidden');
      return;
    }

    suggestionBox.innerHTML = suggestions
      .map((item) => `<div class="suggestion-item">${escapeHtml(item)}</div>`)
      .join('');
    suggestionBox.classList.remove('hidden');

    suggestionBox.querySelectorAll('.suggestion-item').forEach((node) => {
      node.addEventListener('click', () => {
        queryInput.value = node.textContent || '';
        suggestionBox.classList.add('hidden');
      });
    });
  } catch (error) {
    console.error(error);
  }
}

async function analyzeFile(file) {
  const formData = new FormData();
  formData.append('file', file);

  setStatus(`正在分析文件：${file.name}`);
  try {
    const response = await fetch(`${API_BASE}/api/files/analyze`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      const err = await response.json();
      throw new Error(err.detail || `HTTP ${response.status}`);
    }

    const data = await response.json();
    renderFileResult(data);
    switchTab('file');
    setStatus('文件分析完成。', true);
  } catch (error) {
    console.error(error);
    setStatus(`文件分析失败：${error.message}`);
  }
}

function bindEvents() {
  document.querySelectorAll('.domain-btn').forEach((btn) => {
    btn.addEventListener('click', () => setActiveDomain(btn));
  });

  document.querySelectorAll('.tab').forEach((btn) => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });

  searchBtn.addEventListener('click', performSearch);

  queryInput.addEventListener('input', () => {
    window.clearTimeout(window.__suggestTimer);
    window.__suggestTimer = window.setTimeout(fetchSuggestions, 260);
  });

  document.addEventListener('click', (event) => {
    if (!suggestionBox.contains(event.target) && event.target !== queryInput) {
      suggestionBox.classList.add('hidden');
    }
  });

  uploadBtn.addEventListener('click', () => fileInput.click());
  fileInput.addEventListener('change', () => {
    const file = fileInput.files?.[0];
    if (file) {
      analyzeFile(file);
      fileInput.value = '';
    }
  });

  voiceBtn.addEventListener('click', () => {
    setStatus('语音输入为占位功能，可接入 Web Speech API。');
  });

  themeToggle.addEventListener('click', () => {
    const root = document.documentElement;
    const nextTheme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    root.dataset.theme = nextTheme;
    localStorage.setItem('dr_theme', nextTheme);
  });

  document.addEventListener('keydown', (event) => {
    if (event.ctrlKey && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      queryInput.focus();
    }
    if (event.ctrlKey && event.key === 'Enter') {
      event.preventDefault();
      performSearch();
    }
  });
}

function boot() {
  const savedTheme = localStorage.getItem('dr_theme');
  if (savedTheme) {
    document.documentElement.dataset.theme = savedTheme;
  }

  renderSearchResult({
    summary: '输入问题后开始检索。',
    key_points: ['支持雷达/通信/导航/芯片方向。'],
    detailed_analysis: {
      background: '等待查询',
      methodology: '等待查询',
      results: '等待查询',
      conclusions: '等待查询',
    },
    sources: [],
    related_topics: [],
    follow_up_questions: [],
    outline: ['1. 输入问题', '2. 选择模式', '3. 查看结果'],
    mindmap_data: 'graph TD\n  Start[输入问题] --> Search[点击深度搜索]',
    query_meta: { domain: 'general', cache_hit: false },
    cost_meta: { estimated_input_tokens: 0, estimated_output_tokens: 0 },
  });

  bindEvents();
}

boot();
