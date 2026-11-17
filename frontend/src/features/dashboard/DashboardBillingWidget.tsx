import {useQuery} from '@tanstack/react-query';
import {useNavigate} from 'react-router-dom';
import {billOverview} from '../billing/billingApi';

/** Dashboard Module 13 KPI; reads only tenant-scoped server aggregates. */
export default function DashboardBillingWidget({organizationId}:{organizationId?:string}){
 const navigate=useNavigate();
 const query=useQuery({queryKey:['dashboard-billing',organizationId],queryFn:()=>billOverview(organizationId!),enabled:!!organizationId,staleTime:15000,refetchOnMount:'always',refetchOnWindowFocus:true,retry:1});
 if(!organizationId)return <span>—</span>;
 if(query.isPending)return <span aria-label="Loading outstanding invoices">…</span>;
 if(query.isError||!query.data)return <span title="Unable to load outstanding invoices">—</span>;
 const money=Number(query.data.stats.outstanding).toLocaleString('en-US',{style:'currency',currency:'USD',minimumFractionDigits:2,maximumFractionDigits:2});
 return <button type="button" onClick={()=>navigate('/app/billing')} title="Open Invoices & Payments" style={{color:'inherit',border:0,background:'transparent',padding:0,font:'inherit',fontWeight:'inherit',cursor:'pointer',textAlign:'left'}}>{money}</button>;
}
