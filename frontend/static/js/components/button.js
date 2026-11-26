// منشئ أزرار عام: مرّر الخصائص التي تحتاجها فقط.
export function createButton({text="",type="button",variant="primary",size="medium",radius=12,background,color,icon,onClick,disabled=false}={}){
 const button=document.createElement("button");button.type=type;
 button.className=`btn ${variant==="primary"?"btn-primary":"btn-ghost"}`;
 button.textContent=icon?`${icon} ${text}`:text;button.disabled=disabled;
 button.style.borderRadius=`${radius}px`;
 if(background)button.style.background=background;if(color)button.style.color=color;
 button.style.padding=size==="small"?"6px 10px":size==="large"?"13px 20px":"10px 15px";
 if(onClick)button.addEventListener("click",onClick);return button;
}
