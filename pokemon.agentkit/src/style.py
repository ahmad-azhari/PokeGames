# ...existing code...
import gradio as gr

AUTORESIZE_HTML = """
<style>
  textarea { overflow: hidden !important; resize: vertical !important; }
</style>
<script>
  function autoresizeAll(){
    document.querySelectorAll('textarea').forEach(t=>{
      t.style.height = 'auto';
      t.style.height = (t.scrollHeight) + 'px';
    });
  }
  window.addEventListener('load', autoresizeAll);
  setTimeout(autoresizeAll, 300);
  const observer = new MutationObserver(()=>setTimeout(autoresizeAll, 100));
  observer.observe(document.body, {subtree: true, childList: true, characterData: true});
  document.addEventListener('input', e => {
    if(e.target && e.target.tagName === 'TEXTAREA'){
      e.target.style.height = 'auto';
      e.target.style.height = e.target.scrollHeight + 'px';
    }
  });
</script>
"""

def autoresize_html():
    return gr.HTML(AUTORESIZE_HTML)