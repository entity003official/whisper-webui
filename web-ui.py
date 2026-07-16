"""
Whisper 语音转文字 - Web UI
双击 run-webui.bat 启动
"""
import whisper
from flask import Flask, request, jsonify, render_template_string
import os
import time
import glob

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL_DIR = os.path.join(PROJECT_DIR, 'models')

app = Flask(__name__)
model_cache = {}

# 已知模型文件名 → 显示名称
KNOWN_MODELS = {
    'tiny.pt': 'tiny', 'tiny.en.pt': 'tiny.en',
    'base.pt': 'base', 'base.en.pt': 'base.en',
    'small.pt': 'small', 'small.en.pt': 'small.en',
    'medium.pt': 'medium', 'medium.en.pt': 'medium.en',
    'large.pt': 'large', 'large-v1.pt': 'large',
    'large-v2.pt': 'large-v2', 'large-v3.pt': 'large-v3',
    'large-v3-turbo.pt': 'turbo',
}

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Whisper 语音转文字</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: -apple-system, sans-serif; background: #f5f5f5; padding: 20px; }
  .container { max-width: 900px; margin: 0 auto; }
  h1 { text-align: center; color: #333; margin-bottom: 20px; }

  /* 主选项卡 */
  .main-tabs { display: flex; gap: 4px; margin-bottom: 0; }
  .main-tab { padding: 10px 28px; cursor: pointer; border-radius: 8px 8px 0 0;
               border: 1px solid #ddd; border-bottom: none; background: #eee;
               font-size: 15px; font-weight: 500; user-select: none; }
  .main-tab.active { background: #fff; position: relative; top: 1px; }

  .card { background: #fff; border-radius: 0 12px 12px 12px; padding: 24px;
          box-shadow: 0 2px 8px rgba(0,0,0,0.1); margin-bottom: 16px; }
  .card.no-top-radius { border-radius: 0 0 12px 12px; }
  label { display: block; margin-bottom: 4px; color: #555; font-weight: 500; font-size: 13px; }
  select, input[type=text], input[type=file] { width: 100%; padding: 8px 10px;
         border: 1px solid #ddd; border-radius: 6px; margin-bottom: 12px; font-size: 14px; }
  input[type=file] { padding: 6px; }
  .row { display: flex; gap: 12px; }
  .row > * { flex: 1; }
  .btn { width: 100%; padding: 12px; background: #1a73e8; color: #fff; border: none;
         border-radius: 8px; font-size: 15px; cursor: pointer; font-weight: 500; }
  .btn:hover { background: #1557b0; }
  .btn:disabled { background: #999; cursor: not-allowed; }
  .btn-sm { width: auto; padding: 8px 16px; font-size: 13px; display: inline-block; }

  .status { margin-top: 10px; padding: 10px 14px; border-radius: 8px; display: none;
            font-size: 14px; }
  .status.loading { display: block; background: #e8f0fe; color: #1a73e8; }
  .status.done { display: block; background: #e6f4ea; color: #137333; }
  .status.error { display: block; background: #fce8e6; color: #c5221f; }

  textarea { width: 100%; min-height: 180px; padding: 10px; border: 1px solid #ddd;
             border-radius: 6px; font-size: 13px; font-family: monospace; resize: vertical; }

  .sub-tabs { display: flex; gap: 4px; margin-bottom: 10px; }
  .sub-tab { padding: 6px 16px; cursor: pointer; border-radius: 5px 5px 0 0;
             border: 1px solid #ddd; border-bottom: none; background: #f5f5f5;
             font-size: 13px; user-select: none; }
  .sub-tab.active { background: #fff; font-weight: 500; }
  .sub-content { display: none; }
  .sub-content.active { display: block; }

  .info { font-size: 13px; color: #888; margin-top: 8px; }

  /* 批量处理表格 */
  table { width: 100%; border-collapse: collapse; font-size: 13px; margin: 8px 0; }
  th, td { border: 1px solid #ddd; padding: 6px 10px; text-align: left; }
  th { background: #f5f5f5; font-weight: 500; }
  .batch-progress { font-size: 13px; }
  .batch-progress .done { color: #137333; }
  .batch-progress .fail { color: #c5221f; }

  .hidden { display: none !important; }
  .mt-8 { margin-top: 8px; }
  .mb-8 { margin-bottom: 8px; }
  .flex { display: flex; gap: 8px; align-items: center; }
</style>
</head>
<body>
<div class="container">
  <h1>🎤 Whisper 语音转文字</h1>

  <!-- 主选项卡 -->
  <div class="main-tabs">
    <div class="main-tab active" onclick="switchMain('single')">单个文件</div>
    <div class="main-tab" onclick="switchMain('batch')">批量处理</div>
  </div>

  <!-- ==================== 设置面板 ==================== -->
  <div class="card">
    <div class="row">
      <div>
        <label>模型文件夹路径</label>
        <div class="flex">
          <input type="text" id="modelPath" value="{{ model_dir }}" style="margin-bottom:0;flex:1">
          <button class="btn btn-sm" onclick="scanModels()" style="white-space:nowrap">扫描</button>
        </div>
        <div class="info" id="pathInfo"></div>
      </div>
    </div>
    <div class="row">
      <div>
        <label>模型大小</label>
        <select id="modelSize"></select>
      </div>
      <div>
        <label>语言</label>
        <select id="lang">
          <option value="">自动检测</option>
          <option value="Chinese">中文</option>
          <option value="English">English</option>
          <option value="Japanese">日本語</option>
          <option value="Korean">한국어</option>
          <option value="French">Français</option>
          <option value="German">Deutsch</option>
          <option value="Spanish">Español</option>
        </select>
      </div>
    </div>
  </div>

  <!-- ==================== 单个文件 ==================== -->
  <div id="panel-single" class="card">
    <label>选择音频文件</label>
    <input type="file" id="audioFile" accept="audio/*">
    <button class="btn" id="btnSingle">开始转写</button>
    <div id="statusSingle" class="status"></div>

    <div class="sub-tabs" style="margin-top:14px">
      <div class="sub-tab active" onclick="switchSub('single','text')">转写结果</div>
      <div class="sub-tab" onclick="switchSub('single','srt')">字幕 (SRT)</div>
    </div>
    <div id="sub-single-text" class="sub-content active"><textarea id="resultText" placeholder="转写结果会显示在这里..."></textarea></div>
    <div id="sub-single-srt" class="sub-content"><textarea id="resultSrt" placeholder="字幕格式会显示在这里..."></textarea></div>
  </div>

  <!-- ==================== 批量处理 ==================== -->
  <div id="panel-batch" class="card hidden">
    <label>选择多个音频文件</label>
    <input type="file" id="batchFiles" accept="audio/*" multiple>
    <button class="btn" id="btnBatch">开始批量转写</button>
    <div id="statusBatch" class="status"></div>

    <div id="batchProgress" class="batch-progress hidden" style="margin-top:12px">
      <table>
        <thead><tr><th style="width:40px">#</th><th>文件名</th><th style="width:70px">状态</th><th style="width:90px">用时</th></tr></thead>
        <tbody id="batchTable"></tbody>
      </table>
    </div>

    <div class="sub-tabs" style="margin-top:14px">
      <div class="sub-tab active" onclick="switchSub('batch','text')">全部结果</div>
      <div class="sub-tab" onclick="switchSub('batch','srt')">全部字幕</div>
    </div>
    <div id="sub-batch-text" class="sub-content active"><textarea id="batchResultText" placeholder="所有文件的转写结果会合并显示在这里..."></textarea></div>
    <div id="sub-batch-srt" class="sub-content"><textarea id="batchResultSrt" placeholder="所有文件字幕会合并显示在这里..."></textarea></div>
  </div>

  <div class="info" style="text-align:center">💡 模型文件存放在模型文件夹路径指定的目录中</div>
</div>

<script>
// ====== 主选项卡切换 ======
function switchMain(name) {
  document.querySelectorAll('.main-tab').forEach(t => t.classList.remove('active'));
  document.querySelectorAll('#panel-single,#panel-batch').forEach(t => t.classList.add('hidden'));
  if (name === 'single') {
    document.querySelectorAll('.main-tab')[0].classList.add('active');
    document.getElementById('panel-single').classList.remove('hidden');
  } else {
    document.querySelectorAll('.main-tab')[1].classList.add('active');
    document.getElementById('panel-batch').classList.remove('hidden');
  }
}

// ====== 子选项卡切换 ======
function switchSub(panel, name) {
  const tabs = document.querySelectorAll('#' + (panel === 'single' ? 'panel-single' : 'panel-batch') + ' .sub-tab');
  const contents = document.querySelectorAll('#' + (panel === 'single' ? 'panel-single' : 'panel-batch') + ' .sub-content');
  tabs.forEach(t => t.classList.remove('active'));
  contents.forEach(t => t.classList.remove('active'));
  const idx = name === 'text' ? 0 : 1;
  tabs[idx].classList.add('active');
  contents[idx].classList.add('active');
}

// ====== 扫描模型路径 ======
async function scanModels() {
  const path = document.getElementById('modelPath').value.trim();
  if (!path) return;
  document.getElementById('pathInfo').textContent = '扫描中...';
  try {
    const res = await fetch('/scan_models', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({path: path})
    });
    const data = await res.json();
    const sel = document.getElementById('modelSize');
    sel.innerHTML = '';
    if (data.models.length === 0) {
      sel.innerHTML = '<option value="">（该目录没有模型文件）</option>';
      document.getElementById('pathInfo').textContent = '未找到 .pt 模型文件';
    } else {
      let hasTurbo = false, selected = data.models[0].key;
      data.models.forEach(m => {
        const opt = document.createElement('option');
        opt.value = m.key;
        opt.textContent = m.label;
        sel.appendChild(opt);
        if (m.key === 'turbo') { hasTurbo = true; selected = 'turbo'; }
      });
      sel.value = selected;
      document.getElementById('pathInfo').textContent = '找到 ' + data.models.length + ' 个模型';
    }
  } catch(e) {
    document.getElementById('pathInfo').textContent = '扫描失败: ' + e.message;
  }
}

// 页面加载时自动扫描默认路径
window.addEventListener('DOMContentLoaded', () => { scanModels(); });

// ====== 单个文件转写 ======
document.getElementById('btnSingle').onclick = async function() {
  const file = document.getElementById('audioFile').files[0];
  if (!file) { alert('请先选择音频文件'); return; }
  const btn = this; btn.disabled = true; btn.textContent = '转写中...';
  const st = document.getElementById('statusSingle');
  st.className = 'status loading'; st.textContent = '正在处理...';
  const fd = new FormData();
  fd.append('file', file);
  fd.append('model', document.getElementById('modelSize').value);
  fd.append('lang', document.getElementById('lang').value);
  fd.append('model_path', document.getElementById('modelPath').value.trim());
  const t0 = Date.now();
  try {
    const res = await fetch('/transcribe', { method: 'POST', body: fd });
    const data = await res.json();
    if (data.error) throw new Error(data.error);
    document.getElementById('resultText').value = data.text;
    document.getElementById('resultSrt').value = data.srt;
    const secs = ((Date.now() - t0) / 1000).toFixed(1);
    st.className = 'status done';
    st.textContent = '✅ 完成！用时 ' + secs + 's | 语言: ' + data.lang;
  } catch(e) {
    st.className = 'status error'; st.textContent = '❌ 错误: ' + e.message;
  }
  btn.disabled = false; btn.textContent = '开始转写';
};

// ====== 批量转写 ======
document.getElementById('btnBatch').onclick = async function() {
  const files = document.getElementById('batchFiles').files;
  if (!files.length) { alert('请选择至少一个音频文件'); return; }
  const btn = this; btn.disabled = true; btn.textContent = '批量转写中...';
  const st = document.getElementById('statusBatch');
  const prog = document.getElementById('batchProgress');
  const tbody = document.getElementById('batchTable');
  prog.classList.remove('hidden');
  tbody.innerHTML = '';
  for (let i = 0; i < files.length; i++) {
    tbody.innerHTML += '<tr id="br' + i + '"><td>' + (i+1) + '</td><td>' + files[i].name + '</td><td class="batch-dot">等待中</td><td>--</td></tr>';
  }
  st.className = 'status loading'; st.textContent = '共 ' + files.length + ' 个文件，开始处理...';
  const modelVal = document.getElementById('modelSize').value;
  const langVal = document.getElementById('lang').value;
  const modelPathVal = document.getElementById('modelPath').value.trim();
  let allText = '', allSrt = '', ok = 0, fail = 0;

  for (let i = 0; i < files.length; i++) {
    const row = document.getElementById('br' + i);
    row.querySelector('.batch-dot').textContent = '处理中';
    const fd = new FormData();
    fd.append('file', files[i]);
    fd.append('model', modelVal);
    fd.append('lang', langVal);
    fd.append('model_path', modelPathVal);
    const t0 = Date.now();
    try {
      const res = await fetch('/transcribe', { method: 'POST', body: fd });
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      const secs = ((Date.now() - t0) / 1000).toFixed(1);
      row.querySelector('.batch-dot').textContent = '✓';
      row.querySelector('.batch-dot').className = 'batch-dot done';
      row.cells[3].textContent = secs + 's';
      allText += '===== ' + files[i].name + ' =====\n' + data.text + '\n\n';
      allSrt += '===== ' + files[i].name + ' =====\n' + data.srt + '\n\n';
      ok++;
    } catch(e) {
      const secs = ((Date.now() - t0) / 1000).toFixed(1);
      row.querySelector('.batch-dot').textContent = '✗';
      row.querySelector('.batch-dot').className = 'batch-dot fail';
      row.cells[3].textContent = secs + 's';
      allText += '===== ' + files[i].name + ' =====\n[错误] ' + e.message + '\n\n';
      fail++;
    }
    st.textContent = '进度: ' + (i+1) + '/' + files.length + ' (✓' + ok + ' ✗' + fail + ')';
  }
  document.getElementById('batchResultText').value = allText;
  document.getElementById('batchResultSrt').value = allSrt;
  st.className = ok > 0 && fail === 0 ? 'status done' : (ok > 0 ? 'status done' : 'status error');
  st.textContent = '✓' + ok + ' 个成功, ✗' + fail + ' 个失败';
  btn.disabled = false; btn.textContent = '开始批量转写';
};
</script>
</body>
</html>"""


# ======================== Flask 路由 ========================

@app.route('/')
def index():
    return render_template_string(HTML, model_dir=DEFAULT_MODEL_DIR.replace('\\', '/'))


@app.route('/scan_models', methods=['POST'])
def scan_models():
    """扫描指定目录下的 .pt 模型文件"""
    path = request.json.get('path', '')
    if not path or not os.path.isdir(path):
        return jsonify({'models': []})
    files = glob.glob(os.path.join(path, '*.pt'))
    models = []
    seen = set()
    for f in files:
        name = os.path.basename(f)
        key = KNOWN_MODELS.get(name)
        if key and key not in seen:
            size = os.path.getsize(f)
            label = f"{key} ({_fmt_size(size)})"
            models.append({'key': key, 'label': label, 'file': name})
            seen.add(key)
    # 如果没找到已知模型，把所有 .pt 按文件名显示
    if not models:
        for f in files:
            name = os.path.basename(f)
            key = name.replace('.pt', '')
            size = os.path.getsize(f)
            models.append({'key': key, 'label': f"{key} ({_fmt_size(size)})", 'file': name})
    return jsonify({'models': models})


@app.route('/transcribe', methods=['POST'])
def transcribe():
    file = request.files['file']
    model_key = request.form.get('model', 'turbo')
    lang = request.form.get('lang', '')
    model_path = request.form.get('model_path', '') or DEFAULT_MODEL_DIR

    tmp = os.path.join(PROJECT_DIR, 'temp_audio_' + str(int(time.time())))
    file.save(tmp)

    try:
        # 从缓存加载（缓存 key 按路径+模型区分）
        cache_key = model_path + '::' + model_key
        if cache_key not in model_cache:
            model_cache[cache_key] = whisper.load_model(model_key, download_root=model_path)
        model = model_cache[cache_key]

        opts = {}
        if lang:
            opts['language'] = lang

        t0 = time.time()
        result = model.transcribe(tmp, **opts)
        elapsed = time.time() - t0

        # 生成 SRT
        srt_lines = []
        for i, seg in enumerate(result["segments"], 1):
            srt_lines.append(str(i))
            srt_lines.append(f"{_fmt(seg['start'])} --> {_fmt(seg['end'])}")
            srt_lines.append(seg["text"].strip() + "\n")
        srt = "\n".join(srt_lines)

        return jsonify({
            'text': result['text'],
            'srt': srt,
            'lang': result.get('language', 'unknown'),
            'time': round(elapsed, 1),
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _fmt(secs):
    h = int(secs // 3600)
    m = int((secs % 3600) // 60)
    s = int(secs % 60)
    ms = int((secs - int(secs)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _fmt_size(size):
    if size < 1024 * 1024:
        return f"{size/1024:.0f}KB"
    elif size < 1024 * 1024 * 1024:
        return f"{size/(1024*1024):.0f}MB"
    else:
        return f"{size/(1024*1024*1024):.2f}GB"


if __name__ == '__main__':
    import webbrowser
    import socket
    port = 5000
    while True:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(('127.0.0.1', port))
            s.close()
            break
        except OSError:
            port += 1
    webbrowser.open(f'http://127.0.0.1:{port}')
    print(f'打开浏览器访问: http://127.0.0.1:{port}')
    app.run(host='127.0.0.1', port=port, debug=False)
