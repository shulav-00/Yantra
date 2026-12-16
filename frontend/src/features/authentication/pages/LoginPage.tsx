import {type FormEvent} from 'react'
import {useAuth} from '../../../core/auth/AuthProvider'
import {useTask} from '../../../shared/hooks/useTask'
import {Feedback} from '../../../shared/components/Feedback'
export function LoginPage(){const {signIn,error}=useAuth(),task=useTask();function submit(e:FormEvent<HTMLFormElement>){e.preventDefault();const d=new FormData(e.currentTarget);task.run(()=>signIn(String(d.get('username')),String(d.get('password'))))}return <main className="login"><form className="panel" onSubmit={submit}><h1>Yantra administration</h1><p>Sign in with a platform administrator account.</p><Feedback error={task.error||error}/><fieldset disabled={task.busy}><label>Username<input name="username" autoComplete="username" required/></label><label>Password<input name="password" type="password" autoComplete="current-password" required/></label><button>Sign in</button></fieldset><a href="/">Return to ordering site</a></form></main>}
