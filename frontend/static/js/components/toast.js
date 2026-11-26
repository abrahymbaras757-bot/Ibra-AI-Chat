export function showToast(message){
 const region=document.querySelector("#toastRegion"),toast=document.createElement("div");
 toast.className="toast";toast.textContent=message;region.append(toast);
 window.setTimeout(()=>toast.remove(),3200);
}
