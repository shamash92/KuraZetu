import React, {Suspense, lazy} from "react";
import {Navigate, Outlet, Route, Routes, useLocation} from "react-router-dom";

import LandingPage from "../landing-pages";
import {SignupVerificationSessionProvider} from "../auth/signup/SignupVerificationSession";
import {useAuth} from "../authContext";
import {NotFound} from "./NotFound";

const RegistrationSuccessPage = lazy(() => import("../auth/signup/RegistrationSuccess"));
const SignupComponent = lazy(() => import("../auth/signup/index"));
const SignupForm = lazy(() => import("../auth/signup/signupForm"));
const PhoneVerification = lazy(() => import("../auth/signup/PhoneVerification"));
const PasswordReset = lazy(() => import("../auth/passwordReset/PasswordReset"));
const UserDashBoard = lazy(() => import("../dashboards/results/home"));
const ReviewDashboard = lazy(() => import("../dashboards/review"));
const ReviewApplications = lazy(() => import("../dashboards/review/applications"));
const PartyAgents = lazy(() => import("../dashboards/agents"));
const AgentInvitation = lazy(() => import("../dashboards/agents/invitation"));
const DashboardOnboarding = lazy(() =>
    import("../dashboards/access").then((m) => ({default: m.DashboardOnboarding})),
);
const DashboardAccess = lazy(() =>
    import("../dashboards/access").then((m) => ({default: m.DashboardAccess})),
);
const APKDownloadPage = lazy(() => import("../pages/APKDownload"));
const BrandLayout = lazy(() => import("../brand"));
const BrandIndex = lazy(() =>
    import("../brand").then((m) => ({default: m.BrandIndex})),
);
const BrandSection = lazy(() =>
    import("../brand").then((m) => ({default: m.BrandSection})),
);
const GameLandingPage = lazy(() => import("../game"));
const Library = lazy(() =>
    import("../specs").then((m) => ({default: m.Library})),
);
const NewSpecification = lazy(() =>
    import("../specs").then((m) => ({default: m.NewSpecification})),
);
const Editor = lazy(() =>
    import("../specs").then((m) => ({default: m.Editor})),
);
const DocumentSetPage = lazy(() =>
    import("../specs").then((m) => ({default: m.DocumentSetPage})),
);
const SpecificationPage = lazy(() =>
    import("../specs").then((m) => ({default: m.SpecificationPage})),
);

function RouteFallback() {
    return (
        <div
            role="status"
            aria-live="polite"
            className="flex min-h-[40vh] w-full items-center justify-center p-8 text-sm text-gray-500"
        >
            Loading…
        </div>
    );
}

class ChunkErrorBoundary extends React.Component<
    {children: React.ReactNode},
    {hasError: boolean}
> {
    constructor(props: {children: React.ReactNode}) {
        super(props);
        this.state = {hasError: false};
    }

    static getDerivedStateFromError() {
        return {hasError: true};
    }

    render() {
        if (this.state.hasError) {
            return (
                <div
                    role="alert"
                    className="flex min-h-[40vh] w-full flex-col items-center justify-center gap-3 p-8 text-center text-sm text-gray-700"
                >
                    <p>This page failed to load. Check your connection and try again.</p>
                    <button
                        type="button"
                        onClick={() => window.location.reload()}
                        className="rounded border border-gray-300 px-3 py-1.5 font-medium hover:bg-gray-100 active:bg-gray-200 focus-visible:outline focus-visible:outline-2"
                    >
                        Reload page
                    </button>
                </div>
            );
        }
        return this.props.children;
    }
}

/**
 * Leaves the React router for a Django-rendered page.
 *
 * `Navigate` only moves within this route table, and the site root is served by
 * Django, so a signed-in visitor sent there needs a real page load.
 */
function RedirectToSite({to}: {to: string}) {
    React.useEffect(() => {
        window.location.replace(to);
    }, [to]);

    return null;
}

/**
 * Renders `children` only for someone who arrived by finishing signup.
 *
 * The signup form sets `justRegistered` when it navigates; opening the URL
 * directly carries no such state, and there is no registration to confirm.
 * React Router keeps the flag in `history.state`, so a refresh or a
 * back/forward still counts as having arrived properly.
 */
function RequireJustRegistered({children}: {children: React.ReactElement}) {
    const {state} = useLocation();

    if ((state as {justRegistered?: boolean} | null)?.justRegistered !== true) {
        return <Navigate to="/ui/signup/" replace />;
    }

    return children;
}

/** Keeps a verified signup ticket in memory only while completing signup. */
function SignupVerificationLayout() {
    return (
        <SignupVerificationSessionProvider>
            <Outlet />
        </SignupVerificationSessionProvider>
    );
}

function RoutesApp() {
    const isAuthenticated = useAuth();

    return (
        <ChunkErrorBoundary>
            <Suspense fallback={<RouteFallback />}>
                <Routes>
                    <Route path="/ui/" element={<LandingPage />} />
                    <Route path="/ui/download-apk/" element={<APKDownloadPage />} />
                    <Route path="/ui/brand/" element={<BrandLayout />}>
                        <Route index element={<BrandIndex />} />
                        <Route path=":section/" element={<BrandSection />} />
                    </Route>
                    <Route path="/ui/game/" element={<GameLandingPage />} />
                    <Route path="/ui/password-reset/" element={<PasswordReset />} />
                    <Route path="/ui/specs/" element={<Library />} />
                    <Route path="/ui/specs/author/" element={<NewSpecification />} />
                    <Route path="/ui/specs/author/:slug/" element={<Editor />} />
                    <Route path="/ui/specs/sets/:slug/" element={<DocumentSetPage />} />
                    <Route path="/ui/specs/:slug/" element={<SpecificationPage />} />

                    <Route
                        path="/ui/dashboards/onboarding/"
                        element={<DashboardOnboarding />}
                    />
                    <Route path="/ui/dashboards/:id/access/" element={<DashboardAccess />} />

                    {/* Public Routes */}

                    {isAuthenticated ? (
                        <>
                            <Route path="/ui/dashboards/user/" element={<UserDashBoard />} />
                            <Route path="/ui/review/" element={<ReviewDashboard />} />
                            <Route path="/ui/review/applications/" element={<ReviewApplications />} />
                            <Route path="/ui/agents/" element={<PartyAgents />} />
                            <Route path="/ui/invitation/" element={<AgentInvitation />} />
                            {/* Signing up again is not a thing an account holder does. */}
                            <Route path="/ui/signup/*" element={<RedirectToSite to="/" />} />
                        </>
                    ) : (
                        <>
                            <Route path="/ui/review/" element={<RedirectToSite to="/accounts/login/" />} />
                            <Route path="/ui/review/applications/" element={<RedirectToSite to="/accounts/login/" />} />
                            <Route path="/ui/invitation/" element={<RedirectToSite to="/accounts/login/" />} />
                            <Route element={<SignupVerificationLayout />}>
                                <Route path="/ui/signup/" element={<SignupComponent />} />
                                <Route
                                    path="/ui/signup/verify/:wardCode/:pollingCenterCode/"
                                    element={<PhoneVerification />}
                                />
                                <Route
                                    path="/ui/signup/accounts/:wardCode/:pollingCenterCode/"
                                    element={<SignupForm />}
                                />
                            </Route>
                            <Route
                                path="/ui/signup/accounts/registration-success/"
                                element={
                                    <RequireJustRegistered>
                                        <RegistrationSuccessPage />
                                    </RequireJustRegistered>
                                }
                            />
                        </>
                    )}

                    {/* 404 fallback route */}
                    <Route path="*" element={<NotFound isAuthenticated={isAuthenticated} />} />
                </Routes>
            </Suspense>
        </ChunkErrorBoundary>
    );
}

export default RoutesApp;
