document.querySelectorAll("table.sortable").forEach(function(t){
  var ths=t.tHead.rows[0].cells;
  function sortBy(th,i){
    var asc=th.getAttribute("aria-sort")!=="ascending";
    Array.prototype.forEach.call(ths,function(x){x.classList.remove("sorted-asc","sorted-desc");x.removeAttribute("aria-sort")});
    th.classList.add(asc?"sorted-asc":"sorted-desc");
    th.setAttribute("aria-sort",asc?"ascending":"descending");
    var rows=Array.prototype.slice.call(t.tBodies[0].rows);
    rows.sort(function(a,b){
      var x=a.cells[i],y=b.cells[i];
      var xv=x.getAttribute("data-v"),yv=y.getAttribute("data-v");
      if(xv!==null&&yv!==null){
        var xn=xv===""?NaN:parseFloat(xv),yn=yv===""?NaN:parseFloat(yv);
        if(isNaN(xn)&&isNaN(yn))return 0;if(isNaN(xn))return 1;if(isNaN(yn))return -1;
        return asc?xn-yn:yn-xn;}
      var c=x.textContent.localeCompare(y.textContent,undefined,{numeric:true});
      return asc?c:-c;
    });
    rows.forEach(function(r){t.tBodies[0].appendChild(r)});
  }
  Array.prototype.forEach.call(ths,function(th,i){
    th.tabIndex=0;
    th.addEventListener("click",function(){sortBy(th,i)});
    th.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();sortBy(th,i)}});
  });
});
