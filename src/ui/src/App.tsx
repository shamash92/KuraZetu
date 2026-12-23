import React from "react";

import RoutesApp from "./routes";
import {QueryClientProvider} from "@tanstack/react-query";
import {Toaster} from "@/src/@/components/ui/sonner";

import {queryClient} from "./api/queryClient";
import {AuthProvider, UserProvider} from "./authContext";

function App() {
    return (
        <div className="flex flex-col items-center justify-start w-full min-h-screen">
            <QueryClientProvider client={queryClient}>
                <AuthProvider>
                    <UserProvider>
                        <Toaster
                            icons={{
                                success: null,
                                info: null,
                                warning: null,
                                error: null,
                                loading: null,
                            }}
                        />
                        <RoutesApp />
                    </UserProvider>
                </AuthProvider>
            </QueryClientProvider>
        </div>
    );
}

export default App;
