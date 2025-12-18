(function(){
  function onClickCard(card){
    const model = card.getAttribute('data-model') || '';
    const score = card.getAttribute('data-score') || '';
    const label = score ? `${model} — ${score}%` : model;

    // get image from inside the card (works for both dataset images and placeholders)
    let imgSrc = "";
    const imgEl = card.querySelector && card.querySelector("img");
    if (imgEl && imgEl.getAttribute("src")) imgSrc = imgEl.getAttribute("src");

    if (window.__PHONE3D__) {
      if (typeof window.__PHONE3D__.setLabel === 'function') window.__PHONE3D__.setLabel(label);
      if (imgSrc && typeof window.__PHONE3D__.setImage === 'function') window.__PHONE3D__.setImage(imgSrc);
    }
  }

  document.addEventListener('click', function(e){
    const card = e.target.closest && e.target.closest('.result-card');
    if (card) onClickCard(card);
  });


  // Auto-show the first result in the 3D preview (if any)
  document.addEventListener("DOMContentLoaded", function () {
    const first = document.querySelector && document.querySelector(".result-card");
    if (first) onClickCard(first);
  });
})();

