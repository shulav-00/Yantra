import {api,all} from '../../../core/api/client'
import type {Invoice} from '../types'
export const paymentsService={invoices:()=>all<Invoice>('payments/invoices/'),assignAccount:(id:number,account_id:string)=>api('payments/admin/trucks/'+id+'/account/','POST',{account_id}),generateInvoice:(id:number)=>api('payments/admin/trucks/'+id+'/invoice/','POST',{})}
