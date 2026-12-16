import {api,all} from '../../../core/api/client'
import type {Plan,Subscription} from '../types'
export const subscriptionsService={plans:()=>all<Plan>('subscriptions/admin/plans/'),create:(data:Partial<Plan>)=>api<Plan>('subscriptions/admin/plans/','POST',data),update:(id:number,data:Partial<Plan>)=>api<Plan>('subscriptions/admin/plans/'+id+'/','PATCH',data),list:()=>all<Subscription>('subscriptions/')}
