import type { Metadata } from "next";
import LoginForm from "@/components/LoginForm";
import { Suspense } from "react";
import { cmsMetadataForPath } from "@/lib/cms-metadata";

export async function generateMetadata(): Promise<Metadata> {
  return {
    ...(await cmsMetadataForPath("/login/", {
      title: "Log in | BoardingEdu",
      description: "Sign in to your BoardingEdu parent account to manage shortlists and enquiries.",
    })),
    robots: { index: false, follow: true },
  };
}

export default function LoginPage() {
  return (
    <Suspense fallback={<p className="account-loading">Loading login…</p>}>
      <LoginForm />
    </Suspense>
  );
}
