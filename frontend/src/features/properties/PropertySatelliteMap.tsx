import LeadPropertyMap from "../leads/components/LeadPropertyMap";
/** Reuses the same satellite preview as Leads, without an extra API key. */
export default function PropertySatelliteMap({street,unit,city,state,postal,country}:{street:string;unit?:string;city:string;state?:string;postal?:string;country?:string}) {
  return <div className="p5d-map"><LeadPropertyMap street={street} unit={unit} city={city} state={state} postal={postal} country={country}/><small>Address match is not verified. Map imagery is not a parcel survey.</small></div>;
}
