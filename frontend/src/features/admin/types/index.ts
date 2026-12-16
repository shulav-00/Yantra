export interface Truck{id:number;name:string;location:string;description:string;is_active:boolean;is_open:boolean;auto_accept_orders:boolean}
export interface Plan{id:number;name:string;description:string;audience:'truck'|'customer';billing_model:'hourly'|'monthly'|'free';rate:string;is_active:boolean;max_menus:number|null;max_menu_items:number|null}
export interface Invoice{id:string;food_truck:number;total:string;currency:string;paid_at:string|null}
export interface Subscription{id:number;food_truck:number|null;user:number|null;plan_name:string;status:string;agreed_rate:string;billing_model:string}
