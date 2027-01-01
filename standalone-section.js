/* AS WORLD — standalone category loader.
   Loads the shared site document into this URL (no iframe), then opens the requested section. */
(function(){
  const script=document.currentScript;
  if(!script)return;
  const sectionId=script.dataset.target||'latest-news';
  const sectionTitle=script.dataset.title||'قسم AS WORLD';
  const description=script.dataset.description||'قسم من أقسام AS WORLD.';
  const canonical=script.dataset.canonical||location.href;
  const esc=s=>String(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  const loading=document.getElementById('section-loading');
  fetch('../index.html',{cache:'no-cache'})
    .then(response=>{if(!response.ok)throw new Error('HTTP '+response.status);return response.text()})
    .then(html=>{
      html=html.replace(/<head([^>]*)>/i,'<head$1>\n<base href="../">');
      const replacements=[
        [/<title>[\s\S]*?<\/title>/i,'<title>'+esc(sectionTitle)+'</title>'],
        [/<meta name="description" content="[^"]*">/i,'<meta name="description" content="'+esc(description)+'">'],
        [/<link rel="canonical" href="[^"]*">/i,'<link rel="canonical" href="'+esc(canonical)+'">'],
        [/<meta property="og:title" content="[^"]*">/i,'<meta property="og:title" content="'+esc(sectionTitle)+'">'],
        [/<meta property="og:description" content="[^"]*">/i,'<meta property="og:description" content="'+esc(description)+'">'],
        [/<meta property="og:url" content="[^"]*">/i,'<meta property="og:url" content="'+esc(canonical)+'">'],
        [/<meta name="twitter:title" content="[^"]*">/i,'<meta name="twitter:title" content="'+esc(sectionTitle)+'">'],
        [/<meta name="twitter:description" content="[^"]*">/i,'<meta name="twitter:description" content="'+esc(description)+'">']
      ];
      for(const [pattern,value] of replacements)html=html.replace(pattern,value);
      const boot='<script>(function(){const id='+JSON.stringify(sectionId)+',title='+JSON.stringify(sectionTitle)+',originalOpen=window.openCategory;function patchBack(){const screen=document.getElementById("categoryScreen"),oldBack=screen&&screen.querySelector(".category-back");if(oldBack){const back=oldBack.cloneNode(true);back.textContent="← العودة إلى الصفحة الرئيسية";oldBack.replaceWith(back);back.addEventListener("click",function(){location.href=new URL("../index.html",location.href).href})}}function openStandalone(id,title){if(typeof originalOpen!=="function")return;originalOpen.call(window,id,title);patchBack()}if(typeof originalOpen==="function"){window.openCategory=openStandalone;openStandalone(id,title)}else{setTimeout(function(){if(typeof window.openCategory==="function"){window.openCategory=openStandalone;openStandalone(id,title)}},100)}window.addEventListener("popstate",function(){if(!location.hash.startsWith("#section-"))location.href=new URL("../index.html",location.href).href},{once:true})})();<\/script>';
      const bodyEnd=html.toLowerCase().lastIndexOf('</body>');
      if(bodyEnd<0)throw new Error('تعذر العثور على نهاية الصفحة');
      html=html.slice(0,bodyEnd)+boot+'\n'+html.slice(bodyEnd);
      document.open();document.write(html);document.close();
    })
    .catch(error=>{
      if(loading)loading.innerHTML='<div><h1>تعذر فتح القسم</h1><p>تحقق من اتصال الإنترنت ثم أعد المحاولة.</p><a href="../index.html">العودة إلى الصفحة الرئيسية</a></div>';
      else document.body.textContent='تعذر تحميل القسم. '+error.message;
    });
})();