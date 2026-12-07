import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Eye, EyeOff } from "lucide-react";
import { useAuth } from "../context/AuthContext";

function VendorRegistration() {
  const { vendorSignup } = useAuth();
  const navigate = useNavigate();
  const [values, setValues] = useState({
    full_name: "",
    email: "",
    password: "",
    business_name: "",
    description: "",
    phone: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const update = (event) => {
    setValues((current) => ({ ...current, [event.target.name]: event.target.value }));
  };

  const submit = async (event) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await vendorSignup(values);
      navigate("/vendor", { replace: true });
    } catch (requestError) {
      setError(requestError.message || "Could not create your vendor account.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="vendor-registration-page">
      <form className="vendor-registration-card" onSubmit={submit}>
        <p className="eyebrow">JAGA EVENTS · PARTNER WITH US</p>
        <h1>Register your business</h1>
        <p className="muted">Submit your details for admin review. You can sign in on the existing login page after registration.</p>
        <label>
          Your name
          <input name="full_name" value={values.full_name} onChange={update} autoComplete="name" maxLength={100} required />
        </label>
        <label>
          Business name
          <input name="business_name" value={values.business_name} onChange={update} maxLength={150} required />
        </label>
        <label>
          Business description
          <textarea name="description" value={values.description} onChange={update} maxLength={5000} rows={3} />
        </label>
        <label>
          Phone number
          <input name="phone" type="tel" value={values.phone} onChange={update} autoComplete="tel" minLength={7} maxLength={30} required />
        </label>
        <label>
          Email address
          <input name="email" type="email" value={values.email} onChange={update} autoComplete="email" required />
        </label>
        <label>
          Password
          <span className="password-field">
            <input name="password" type={showPassword ? "text" : "password"} value={values.password} onChange={update} autoComplete="new-password" minLength={8} maxLength={128} required />
            <button type="button" className="password-toggle" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword((visible) => !visible)}>
              {showPassword ? <EyeOff size={20} aria-hidden="true" /> : <Eye size={20} aria-hidden="true" />}
            </button>
          </span>
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn full" type="submit" disabled={busy}>{busy ? "Creating account…" : "Submit vendor application"}</button>
        <p className="vendor-registration-login">Already registered? <Link to="/login">Sign in</Link></p>
      </form>
    </div>
  );
}

export default VendorRegistration;
