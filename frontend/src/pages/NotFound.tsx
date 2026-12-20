import { Link } from "react-router-dom";
import { PageHeader } from "../components/PageHeader";

export function NotFound() {
  return (
    <div>
      <PageHeader title="Page not found" intro="This address does not match any UrbanFlow page." />
      <Link to="/" className="text-shield underline">Go to the network overview</Link>
    </div>
  );
}
