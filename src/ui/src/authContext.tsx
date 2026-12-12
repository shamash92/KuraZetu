import React, {createContext, useContext} from "react";

const djangoAuth = {djangoAuthenticated: window.djangoAuthenticated || "false"};

const djangoUserDetails = {
    djangoUserPhoneNumber: window.djangoUserPhoneNumber || null,
    djangoUserPollingCenterCode: window.djangoUserPollingCenterCode || null,
    djangoUserPollingCenterName: window.djangoUserPollingCenterName || null,
    djangoUserWardNumber: window.djangoUserWardNumber || null,
    djangoUserWardName: window.djangoUserWardName || null,
    djangoUserConstName: window.djangoUserConstName || null,
    djangoUserConstNumber: window.djangoUserConstNumber || null,
    djangoUserCountyName: window.djangoUserCountyName || null,
    djangoUserCountyNumber: window.djangoUserCountyNumber || null,
};

const isAuthenticated: boolean = djangoAuth["djangoAuthenticated"] === "true";

const AuthContext = createContext<boolean>(false);

type DjangoUser = {
    djangoUserPhoneNumber: string | null;
    djangoUserPollingCenterCode: string | null;
    djangoUserPollingCenterName: string | null;
    djangoUserWardNumber: number | null;
    djangoUserWardName: string | null;
    djangoUserConstName: string | null;
    djangoUserConstNumber: number | null;
    djangoUserCountyName: string | null;
    djangoUserCountyNumber: number | null;
};

const UserContext = createContext<DjangoUser>({
    djangoUserPhoneNumber: null,
    djangoUserPollingCenterCode: null,
    djangoUserPollingCenterName: null,
    djangoUserWardNumber: null,
    djangoUserWardName: null,
    djangoUserConstName: null,
    djangoUserConstNumber: null,
    djangoUserCountyName: null,
    djangoUserCountyNumber: null,
});

export function AuthProvider({children}: {children: React.ReactNode}) {
    return (
        <AuthContext.Provider value={isAuthenticated}>{children}</AuthContext.Provider>
    );
}

export function UserProvider({children}: {children: React.ReactNode}) {
    return (
        <UserContext.Provider value={djangoUserDetails}>
            {children}
        </UserContext.Provider>
    );
}

export function useAuth() {
    return useContext(AuthContext);
}

export function useUser() {
    return useContext(UserContext);
}
