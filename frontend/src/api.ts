export interface User { id:number; name:string; team:string; role:'manager'|'employee'; payroll:number }
export interface Task { id:number; title:string; assignee:string; assigned_to:number; due:string; done:number }
export interface Post { id:number; title:string; body:string; author:string; created:string }
export interface Workspace {user:User; tasks:Task[]; updates:Post[]; people:{id:number;name:string}[]; feedback:Omit<Post,'title'>[]}
export interface Demo {name:string; email:string; label:string; password:string}
export class ApiError extends Error { constructor(public status:number, message:string){super(message)} }
export async function api<T>(url:string, method='GET', body?:object):Promise<T>{
  const multipart = body instanceof FormData;
  const res = await fetch('/api/'+url,{method,credentials:'same-origin',headers:body && !multipart ? {'Content-Type':'application/json'} : {},body:multipart ? body : body ? JSON.stringify(body) : undefined});
  if(!res.ok){
    const error=await res.json().catch(()=>({}));
    throw new ApiError(res.status,typeof error.detail === 'string'?error.detail:'Check the form and try again.');
  }
  return res.status===204 ? undefined as T : res.json();
}
export function message(error:unknown){return error instanceof Error ? error.message : 'Could not reach StaffFlow. Please try again.'}
export function dateLabel(value:string){return new Date(value.slice(0,10)+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})}
