import {api,all} from '../../../core/api/client'
import type {User} from '../../../core/auth/AuthProvider'
export const usersService={list:()=>all<User>('accounts/users/'),grant:(id:number)=>api<User>('accounts/users/'+id+'/roles/','POST',{role:'Food Truck Owner'})}
