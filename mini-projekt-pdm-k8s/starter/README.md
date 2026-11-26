# Rozgrzewka z Kubernetes i Helm

Potrzebujesz działającego Dockera oraz poleceń k3d, kubectl, helm i curl. Wykonuj polecenia z katalogu starter. Przykład używa osobnego klastra i jawnie wskazuje jego kontekst.

~~~sh
k3d cluster create pdm-mini --agents 2 --wait --kubeconfig-switch-context=false
kubectl --context k3d-pdm-mini get nodes
kubectl --context k3d-pdm-mini create namespace pdm-start
~~~

## Manifesty

~~~sh
kubectl --context k3d-pdm-mini -n pdm-start apply -f plain_manifests/
kubectl --context k3d-pdm-mini -n pdm-start rollout status deployment/nginx-deployment --timeout=120s
kubectl --context k3d-pdm-mini -n pdm-start get pods,svc,cm
kubectl --context k3d-pdm-mini -n pdm-start port-forward svc/nginx-service 8080:80
~~~

W drugim terminalu wykonaj `curl -fsS http://127.0.0.1:8080`. Powinna pojawić się strona z tekstem „This page is served via Nginx!”. Zatrzymaj port-forward przez Ctrl+C.

~~~sh
kubectl --context k3d-pdm-mini -n pdm-start delete -f plain_manifests/
~~~

## Helm

~~~sh
helm lint ./helm/nginx-example
helm template demo ./helm/nginx-example -n pdm-start
helm --kube-context k3d-pdm-mini -n pdm-start upgrade --install demo ./helm/nginx-example --wait --timeout 2m
kubectl --context k3d-pdm-mini -n pdm-start port-forward svc/demo-nginx-example 8080:80
~~~

Powtórz sprawdzenie przez curl i zatrzymaj port-forward. Przećwicz zmianę wartości i powrót do pierwszej wersji na świeżo zainstalowanym wydaniu.

~~~sh
helm --kube-context k3d-pdm-mini -n pdm-start upgrade demo ./helm/nginx-example --set replicaCount=2 --wait --timeout 2m
kubectl --context k3d-pdm-mini -n pdm-start get deployment demo-nginx-example
helm --kube-context k3d-pdm-mini -n pdm-start rollback demo 1 --wait --timeout 2m
kubectl --context k3d-pdm-mini -n pdm-start get deployment demo-nginx-example
~~~

Porównaj liczbę gotowych replik po obu poleceniach. Sprawdź, jak w charcie łączą się selektory Service, etykiety podów i wartość replicaCount. Do projektu wykorzystaj układ szablonów i pliku values.yaml.

~~~sh
helm --kube-context k3d-pdm-mini -n pdm-start uninstall demo
kubectl --context k3d-pdm-mini delete namespace pdm-start
~~~

Gdy skończysz pracę z lokalnym klastrem, usuń go poleceniem `k3d cluster delete pdm-mini`.

Starter pochodzi z 2025-lab-k8s-base. Chart używa API apps/v1, a oba przykłady korzystają z Service typu ClusterIP i lokalnego port-forward.
