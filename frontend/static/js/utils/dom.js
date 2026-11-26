export function byId(id){
 const element=document.getElementById(id);
 if(!element)throw new Error(`عنصر الواجهة غير موجود: ${id}`);
 return element;
}
