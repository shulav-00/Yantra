import {createContext,useContext,useEffect,useState,type ReactNode} from 'react'
import * as client from '../api/client'
export interface User{id:number;username:string;email:string;roles:string[]}
type Auth={user:User|null;loading:boolean;error:string;signIn:(u:string,p:string)=>Promise<void>;signOut:()=>Promise<void>}
const Context=createContext<Auth|null>(null)
export function AuthProvider({children}:{children:ReactNode}){
 const [user,setUser]=useState<User|null>(null),[loading,setLoading]=useState(true),[error,setError]=useState('')
 useEffect(()=>{let active=true;(async()=>{try{if(await client.restore()){const u=await client.api<User>('accounts/me/');if(active)setUser(u)}}catch(e){if(active)setError(String(e))}finally{if(active)setLoading(false)}})();return()=>{active=false}},[])
 async function signIn(u:string,p:string){await client.login(u,p);setUser(await client.api<User>('accounts/me/'));setError('')}
 async function signOut(){await client.logout();setUser(null)}
 return <Context.Provider value={{user,loading,error,signIn,signOut}}>{children}</Context.Provider>
}
export function useAuth(){const context=useContext(Context);if(!context)throw Error('AuthProvider missing');return context}
