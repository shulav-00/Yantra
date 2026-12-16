import {useCallback,useEffect,useState} from 'react'
import {usersService} from '../services/users.service'
import {trucksService} from '../services/foodtrucks.service'
import {subscriptionsService} from '../services/subscriptions.service'
import {paymentsService} from '../services/payments.service'
export function useAdminData(){
 const [data,setData]=useState<Awaited<ReturnType<typeof load>>|null>(null),[error,setError]=useState('')
 async function load(){const [users,trucks,plans,subscriptions,invoices]=await Promise.all([usersService.list(),trucksService.list(),subscriptionsService.plans(),subscriptionsService.list(),paymentsService.invoices()]);return {users,trucks,plans,subscriptions,invoices}}
 const reload=useCallback(async()=>{setData(await load());setError('')},[])
 useEffect(()=>{reload().catch(e=>setError(String(e)))},[reload])
 return {data,error,reload}
}
