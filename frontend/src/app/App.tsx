import {useAuth} from '../core/auth/AuthProvider'
import {AdminRoutes} from '../features/admin/routes'
import {LoginPage} from '../features/authentication/pages/LoginPage'
import {useTask} from '../shared/hooks/useTask'
import {Feedback} from '../shared/components/Feedback'
export function App(){const {user,loading,signOut}=useAuth(),task=useTask();if(loading)return <main>Restoring session…</main>;if(!user)return <LoginPage/>;if(!user.roles.includes('Admin'))return <main><h1>Administrator access required</h1><p>Your account cannot access platform administration.</p><Feedback error={task.error}/><a href="/">Return to Yantra</a> <button disabled={task.busy} onClick={()=>task.run(signOut)}>Sign out</button></main>;return <AdminRoutes/>}
