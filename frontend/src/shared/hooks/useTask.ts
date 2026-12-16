import {useState,useRef} from 'react'
export function useTask(){
 const lock=useRef(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[message,setMessage]=useState('')
 async function run(fn:()=>Promise<void>,success=''){if(lock.current)return;lock.current=true;setBusy(true);setError('');setMessage('');try{await fn();setMessage(success)}catch(e){setError(e instanceof Error?e.message:String(e))}finally{lock.current=false;setBusy(false)}}
 return {busy,error,message,run}
}
