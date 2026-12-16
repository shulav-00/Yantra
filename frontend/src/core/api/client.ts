export class ApiError extends Error {
 constructor(public status:number,message:string){super(message)}
}
let access:string|null=null
let csrf:string|null=null
let flight:Promise<boolean>|null=null
async function decode<T>(r:Response):Promise<T>{
 const data=r.status===204?null:await r.json().catch(()=>null)
 if(!r.ok)throw new ApiError(r.status,typeof data?.detail==='string'?data.detail:data?JSON.stringify(data):'Request failed ('+r.status+')')
 return data as T
}
async function auth(action:string,body:unknown={}){
 if(!csrf)csrf=(await decode<{csrfToken:string}>(await fetch('/browser-auth/csrf/',{cache:'no-store'}))).csrfToken
 const r=await fetch('/browser-auth/'+action+'/',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},body:JSON.stringify(body)})
 if(r.status===403)csrf=null
 return decode<{access:string}>(r)
}
export async function login(username:string,password:string){access=(await auth('login',{username,password})).access}
export function restore(){
 if(!flight)flight=(async()=>{try{access=(await auth('refresh')).access;return true}catch(e){access=null;if(e instanceof ApiError&&e.status===401)return false;throw e}})().finally(()=>{flight=null})
 return flight
}
export async function logout(){if(flight)await flight;await auth('logout');access=null}
export async function api<T>(path:string,method='GET',body?:unknown,retry=true):Promise<T>{
 const headers:Record<string,string>={Accept:'application/json'}
 if(access)headers.Authorization='Bearer '+access
 if(body!==undefined)headers['Content-Type']='application/json'
 const r=await fetch('/api/v1/'+path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store'})
 if(r.status===401&&retry&&await restore())return api<T>(path,method,body,false)
 return decode<T>(r)
}
export async function all<T>(path:string):Promise<T[]>{
 const result:T[]=[]
 for(let page=1;;page++){
 const r=await api<T[]|{results:T[],next:string|null}>(path+'?page='+page)
 if(Array.isArray(r))return r
 result.push(...r.results);if(!r.next)return result
 }
}
