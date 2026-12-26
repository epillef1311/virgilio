document.documentElement.dataset.theme='pulso'
try{
 const saved=localStorage.getItem('sentinel.theme')
 if(['matrix','cyberpunk'].includes(saved))document.documentElement.dataset.theme=saved
}catch{}
