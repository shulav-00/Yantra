import {Routes,Route,Navigate} from 'react-router-dom'
import {AdminLayout} from './layouts/AdminLayout'
import {OwnershipPage} from './pages/OwnershipPage'
import {FoodTrucksPage} from './pages/FoodTrucksPage'
import {PlansPage} from './pages/PlansPage'
import {PaymentsPage} from './pages/PaymentsPage'
import {useAdminData} from './hooks/useAdminData'
import {Feedback} from '../../shared/components/Feedback'
export function AdminRoutes(){const {data,error,reload}=useAdminData();if(!data)return <main><Feedback error={error}/>{error?<button onClick={()=>reload().catch(()=>location.reload())}>Retry</button>:<p>Loading platform data…</p>}</main>;return <Routes><Route path="/platform" element={<AdminLayout/>}><Route index element={<section><h1>Platform overview</h1><p>Live totals from the Django API.</p><div className="metrics">{[['Accounts',data.users.length],['Food trucks',data.trucks.length],['Open trucks',data.trucks.filter(t=>t.is_open).length],['Active subscriptions',data.subscriptions.filter(s=>s.status==='active').length],['Unpaid invoices',data.invoices.filter(i=>!i.paid_at).length]].map(([label,value])=><div className="panel" key={label}><p>{label}</p><strong>{value}</strong></div>)}</div></section>}/><Route path="users" element={<OwnershipPage users={data.users} trucks={data.trucks} reload={reload}/>}/><Route path="trucks" element={<FoodTrucksPage trucks={data.trucks} reload={reload}/>}/><Route path="plans" element={<PlansPage plans={data.plans} subscriptions={data.subscriptions} reload={reload}/>}/><Route path="payments" element={<PaymentsPage trucks={data.trucks} invoices={data.invoices} reload={reload}/>}/></Route><Route path="*" element={<Navigate to="/platform/" replace/>}/></Routes>}
