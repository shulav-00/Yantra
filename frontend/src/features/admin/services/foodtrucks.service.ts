import {api,all} from '../../../core/api/client'
import type {Truck} from '../types'
export const trucksService={list:()=>all<Truck>('foodtrucks/manage/'),create:(data:Partial<Truck>)=>api<Truck>('foodtrucks/manage/','POST',data),update:(id:number,data:Partial<Truck>)=>api<Truck>('foodtrucks/manage/'+id+'/','PATCH',data),owners:(id:number)=>api<{owner_ids:number[]}>('foodtrucks/manage/'+id+'/owners/'),membership:(truck:number,user:number,add:boolean)=>api<void>('foodtrucks/manage/'+truck+'/owners/',add?'POST':'DELETE',{user_id:user})}
