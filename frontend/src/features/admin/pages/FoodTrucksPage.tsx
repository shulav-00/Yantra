import {useState,type FormEvent} from 'react'
import {trucksService} from '../services/foodtrucks.service'
import type {Truck} from '../types'
import {useTask} from '../../../shared/hooks/useTask'
import {Feedback} from '../../../shared/components/Feedback'
export function FoodTrucksPage({trucks,reload}:{trucks:Truck[];reload:()=>Promise<void>}){
 const [selected,setSelected]=useState<number|null>(null),task=useTask()
 const truck=trucks.find(t=>t.id===selected)
 function submit(e:FormEvent<HTMLFormElement>){e.preventDefault();const d=new FormData(e.currentTarget);task.run(async()=>{const body={name:String(d.get('name')),location:String(d.get('location')),description:String(d.get('description')),is_active:d.has('active'),auto_accept_orders:d.has('auto')};if(truck)await trucksService.update(truck.id,body);else await trucksService.create(body);await reload()},'Truck saved.')}
 return <section><h1>Food trucks</h1><Feedback error={task.error} message={task.message}/><button onClick={()=>setSelected(null)}>New food truck</button><div className="table-wrap"><table><thead><tr><th>Name</th><th>Location</th><th>Status</th><th>Manage</th></tr></thead><tbody>{trucks.map(t=><tr key={t.id}><td>{t.name}</td><td>{t.location}</td><td>{t.is_open?'Open':t.is_active?'Closed':'Inactive'}</td><td><button className="secondary" onClick={()=>setSelected(t.id)}>Edit</button></td></tr>)}</tbody></table></div><form className="panel" key={selected??'new'} onSubmit={submit}><h2>{truck?'Edit '+truck.name:'Create food truck'}</h2><fieldset disabled={task.busy}><label>Name<input name="name" required maxLength={150} defaultValue={truck?.name}/></label><label>Location<input name="location" maxLength={250} defaultValue={truck?.location}/></label><label>Description<textarea name="description" defaultValue={truck?.description}/></label><label><input name="active" type="checkbox" defaultChecked={truck?.is_active??true}/> Active</label><label><input name="auto" type="checkbox" defaultChecked={truck?.auto_accept_orders??false}/> Automatic acceptance</label><button>Save truck</button></fieldset></form></section>
}
