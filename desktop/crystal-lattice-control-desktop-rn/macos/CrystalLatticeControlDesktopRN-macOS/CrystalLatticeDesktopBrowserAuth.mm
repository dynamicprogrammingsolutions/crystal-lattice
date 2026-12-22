#import <Cocoa/Cocoa.h>
#import <React/RCTBridgeModule.h>
#import <React/RCTEventEmitter.h>

#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

static NSString *const CLCBrowserAuthEventName =
    @"CrystalLatticeDesktopBrowserAuthEvent";
static const NSInteger CLCMinimumCallbackPort = 1024;
static const NSUInteger CLCMaximumCallbackPathBytes = 1024;
static const NSUInteger CLCMaximumHeaderBytes = 16 * 1024;
static const NSTimeInterval CLCAcceptedRequestTimeoutSeconds = 10;
static const NSTimeInterval CLCReceiverLifetimeSeconds = 15 * 60;

static BOOL CLCValidCallbackPath(NSString *path)
{
  if (![path isKindOfClass:[NSString class]] || path.length == 0 ||
      ![path hasPrefix:@"/"] ||
      [path lengthOfBytesUsingEncoding:NSUTF8StringEncoding] >
          CLCMaximumCallbackPathBytes ||
      [path containsString:@"?"] || [path containsString:@"#"] ||
      [path containsString:@"\\"]) {
    return NO;
  }
  NSCharacterSet *invalidCharacters =
      [NSCharacterSet.controlCharacterSet
          mutableCopy];
  [(NSMutableCharacterSet *)invalidCharacters
      formUnionWithCharacterSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
  return [path rangeOfCharacterFromSet:invalidCharacters].location ==
      NSNotFound;
}

@interface CLCDesktopBrowserAuthFlow : NSObject

@property(nonatomic, copy) NSString *flowId;
@property(nonatomic, copy) NSString *callbackPath;
@property(nonatomic, copy) NSString *redirectUri;
@property(nonatomic, copy) NSString *callbackUrl;
@property(nonatomic, assign) NSInteger port;
@property(nonatomic, assign) int listenerFd;
@property(nonatomic, strong) dispatch_source_t acceptSource;
@property(nonatomic, strong) dispatch_source_t lifetimeTimer;

@end

@implementation CLCDesktopBrowserAuthFlow
@end

@interface CrystalLatticeDesktopBrowserAuth : RCTEventEmitter <RCTBridgeModule>

@property(nonatomic, strong)
    NSMutableDictionary<NSString *, CLCDesktopBrowserAuthFlow *> *flows;
@property(nonatomic, strong) dispatch_queue_t receiverQueue;

@end

@implementation CrystalLatticeDesktopBrowserAuth

RCT_EXPORT_MODULE();

+ (BOOL)requiresMainQueueSetup
{
  return YES;
}

- (instancetype)init
{
  if (self = [super init]) {
    _flows = [[NSMutableDictionary alloc] init];
    _receiverQueue =
        dispatch_queue_create("com.crystallattice.desktop.browser-auth",
                              DISPATCH_QUEUE_SERIAL);
    [[NSNotificationCenter defaultCenter]
        addObserver:self
           selector:@selector(applicationWillTerminate:)
               name:NSApplicationWillTerminateNotification
             object:nil];
  }
  return self;
}

- (void)dealloc
{
  [[NSNotificationCenter defaultCenter] removeObserver:self];
  dispatch_sync(self.receiverQueue, ^{
    [self closeAllFlows];
  });
}

- (NSArray<NSString *> *)supportedEvents
{
  return @[ CLCBrowserAuthEventName ];
}

- (void)applicationWillTerminate:(NSNotification *)notification
{
  dispatch_async(self.receiverQueue, ^{
    [self closeAllFlows];
  });
}

RCT_EXPORT_METHOD(prepare
                  : (NSDictionary *)receiver resolver
                  : (RCTPromiseResolveBlock)resolve rejecter
                  : (RCTPromiseRejectBlock)reject)
{
  dispatch_async(self.receiverQueue, ^{
    if (self.flows.count > 0) {
      reject(@"receiver_active", @"A browser login receiver is already active.",
             nil);
      return;
    }

    NSString *owner = receiver[@"owner"];
    NSString *bindHost = receiver[@"bind_host"];
    NSString *advertisedHost = receiver[@"advertised_host"];
    NSString *path = receiver[@"path"];
    NSArray *ports = receiver[@"ports"];
    if (![owner isEqualToString:@"ui"] ||
        ![bindHost isEqualToString:@"127.0.0.1"] ||
        ![advertisedHost isEqualToString:@"localhost"] ||
        ![receiver[@"bind_before_start"] boolValue] ||
        ![receiver[@"one_shot"] boolValue] ||
        !CLCValidCallbackPath(path) ||
        ![ports isKindOfClass:[NSArray class]] || ports.count == 0) {
      reject(@"receiver_contract_invalid",
             @"The desktop browser receiver contract is invalid.", nil);
      return;
    }

    int listenerFd = -1;
    NSInteger selectedPort = 0;
    for (id rawPort in ports) {
      if (![rawPort isKindOfClass:[NSNumber class]]) {
        continue;
      }
      NSInteger port = [rawPort integerValue];
      if (port < CLCMinimumCallbackPort || port > 65535) {
        continue;
      }
      listenerFd = [self bindListenerOnPort:port];
      if (listenerFd >= 0) {
        selectedPort = port;
        break;
      }
    }
    if (listenerFd < 0) {
      reject(@"receiver_bind_failed",
             @"No declared localhost callback port is available.", nil);
      return;
    }

    CLCDesktopBrowserAuthFlow *flow =
        [[CLCDesktopBrowserAuthFlow alloc] init];
    flow.flowId = [NSUUID UUID].UUIDString;
    flow.callbackPath = path;
    flow.port = selectedPort;
    flow.listenerFd = listenerFd;
    flow.redirectUri =
        [NSString stringWithFormat:@"http://localhost:%ld%@",
                                   (long)selectedPort, path];
    self.flows[flow.flowId] = flow;
    [self startAcceptingFlow:flow];
    [self startLifetimeTimerForFlow:flow];

    resolve(@{
      @"flowId" : flow.flowId,
      @"redirectUri" : flow.redirectUri,
    });
  });
}

RCT_EXPORT_METHOD(present
                  : (NSDictionary *)options resolver
                  : (RCTPromiseResolveBlock)resolve rejecter
                  : (RCTPromiseRejectBlock)reject)
{
  NSString *flowId = options[@"flowId"];
  NSString *authorizationUrl = options[@"authorizationUrl"];
  NSDictionary *presentation = options[@"presentation"];
  if (![flowId isKindOfClass:[NSString class]] || flowId.length == 0 ||
      ![authorizationUrl isKindOfClass:[NSString class]] ||
      authorizationUrl.length == 0 ||
      ![presentation[@"kind"] isEqualToString:@"default_system_browser"]) {
    reject(@"presentation_contract_invalid",
           @"The desktop browser presentation contract is invalid.", nil);
    return;
  }

  dispatch_async(self.receiverQueue, ^{
    CLCDesktopBrowserAuthFlow *flow = self.flows[flowId];
    if (flow == nil || flow.listenerFd < 0) {
      reject(@"flow_unavailable", @"The browser login receiver is unavailable.",
             nil);
      return;
    }
    NSURL *url = [NSURL URLWithString:authorizationUrl];
    NSString *scheme = url.scheme.lowercaseString;
    if (url == nil || url.host.length == 0 ||
        (![scheme isEqualToString:@"https"] &&
         ![scheme isEqualToString:@"http"])) {
      reject(@"authorization_url_invalid",
             @"The authorization URL is invalid.", nil);
      return;
    }
    dispatch_async(dispatch_get_main_queue(), ^{
      BOOL opened = [[NSWorkspace sharedWorkspace] openURL:url];
      if (!opened) {
        reject(@"browser_open_failed",
               @"The default system browser could not be opened.", nil);
        return;
      }
      resolve(nil);
    });
  });
}

RCT_EXPORT_METHOD(consumeCallback
                  : (NSString *)flowId resolver
                  : (RCTPromiseResolveBlock)resolve rejecter
                  : (RCTPromiseRejectBlock)reject)
{
  dispatch_async(self.receiverQueue, ^{
    CLCDesktopBrowserAuthFlow *flow = self.flows[flowId];
    if (flow == nil || flow.callbackUrl == nil) {
      resolve([NSNull null]);
      return;
    }
    NSString *callbackUrl = flow.callbackUrl;
    flow.callbackUrl = nil;
    resolve(@{ @"redirectUrl" : callbackUrl });
  });
}

RCT_EXPORT_METHOD(close
                  : (NSString *)flowId resolver
                  : (RCTPromiseResolveBlock)resolve rejecter
                  : (RCTPromiseRejectBlock)reject)
{
  dispatch_async(self.receiverQueue, ^{
    CLCDesktopBrowserAuthFlow *flow = self.flows[flowId];
    if (flow != nil) {
      [self closeFlow:flow remove:YES];
    }
    resolve(nil);
  });
}

- (int)bindListenerOnPort:(NSInteger)port
{
  int listenerFd = socket(AF_INET, SOCK_STREAM, 0);
  if (listenerFd < 0) {
    return -1;
  }

  // Rebind after completed callbacks enter TIME_WAIT; do not share an active
  // listener (SO_REUSEPORT deliberately remains disabled).
  int reuseAddress = 1;
  if (setsockopt(listenerFd, SOL_SOCKET, SO_REUSEADDR, &reuseAddress,
                 sizeof(reuseAddress)) != 0) {
    close(listenerFd);
    return -1;
  }
  int noSigPipe = 1;
  setsockopt(listenerFd, SOL_SOCKET, SO_NOSIGPIPE, &noSigPipe,
             sizeof(noSigPipe));
  int flags = fcntl(listenerFd, F_GETFL, 0);
  if (flags < 0 || fcntl(listenerFd, F_SETFL, flags | O_NONBLOCK) < 0) {
    close(listenerFd);
    return -1;
  }

  struct sockaddr_in address = {};
  address.sin_family = AF_INET;
  address.sin_port = htons((uint16_t)port);
  address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  if (bind(listenerFd, reinterpret_cast<struct sockaddr *>(&address),
           sizeof(address)) != 0 ||
      listen(listenerFd, 4) != 0) {
    int bindError = errno;
    NSLog(@"[BrowserAuth] Receiver port %ld unavailable: %s", (long)port, strerror(bindError));
    close(listenerFd);
    return -1;
  }
  return listenerFd;
}

- (void)startAcceptingFlow:(CLCDesktopBrowserAuthFlow *)flow
{
  dispatch_source_t source =
      dispatch_source_create(DISPATCH_SOURCE_TYPE_READ, flow.listenerFd, 0,
                             self.receiverQueue);
  flow.acceptSource = source;
  int ownedListenerFd = flow.listenerFd;
  dispatch_source_set_cancel_handler(source, ^{
    close(ownedListenerFd);
  });
  __weak CrystalLatticeDesktopBrowserAuth *weakSelf = self;
  NSString *flowId = flow.flowId;
  dispatch_source_set_event_handler(source, ^{
    CrystalLatticeDesktopBrowserAuth *strongSelf = weakSelf;
    CLCDesktopBrowserAuthFlow *current = strongSelf.flows[flowId];
    if (strongSelf == nil || current == nil || current.listenerFd < 0) {
      return;
    }
    [strongSelf acceptOneRequestForFlow:current];
  });
  dispatch_resume(source);
}

- (void)startLifetimeTimerForFlow:(CLCDesktopBrowserAuthFlow *)flow
{
  dispatch_source_t timer =
      dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0,
                             self.receiverQueue);
  flow.lifetimeTimer = timer;
  NSString *flowId = flow.flowId;
  __weak CrystalLatticeDesktopBrowserAuth *weakSelf = self;
  dispatch_source_set_timer(
      timer,
      dispatch_time(DISPATCH_TIME_NOW,
                    (int64_t)(CLCReceiverLifetimeSeconds * NSEC_PER_SEC)),
      DISPATCH_TIME_FOREVER, NSEC_PER_SEC);
  dispatch_source_set_event_handler(timer, ^{
    CrystalLatticeDesktopBrowserAuth *strongSelf = weakSelf;
    CLCDesktopBrowserAuthFlow *current = strongSelf.flows[flowId];
    if (strongSelf == nil || current == nil) {
      return;
    }
    [strongSelf closeFlow:current remove:NO];
    [strongSelf emitEventType:@"failed" flowId:flowId];
  });
  dispatch_resume(timer);
}

- (void)acceptOneRequestForFlow:(CLCDesktopBrowserAuthFlow *)flow
{
  struct sockaddr_in peerAddress = {};
  socklen_t peerLength = sizeof(peerAddress);
  int connectionFd =
      accept(flow.listenerFd,
             reinterpret_cast<struct sockaddr *>(&peerAddress), &peerLength);
  if (connectionFd < 0) {
    if (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR) {
      [self closeFlow:flow remove:NO];
      [self emitEventType:@"failed" flowId:flow.flowId];
    }
    return;
  }
  int connectionFlags = fcntl(connectionFd, F_GETFL, 0);
  if (connectionFlags < 0 ||
      fcntl(connectionFd, F_SETFL, connectionFlags & ~O_NONBLOCK) < 0) {
    close(connectionFd);
    [self closeFlow:flow remove:NO];
    [self emitEventType:@"failed" flowId:flow.flowId];
    return;
  }

  BOOL valid = NO;
  NSString *rejectionCode = nil;
  NSString *callbackUrl =
      [self readCallbackUrlFromConnection:connectionFd
                                     flow:flow
                                    valid:&valid
                            rejectionCode:&rejectionCode];
  BOOL favicon = !valid && [rejectionCode isEqualToString:@"favicon"];
  NSString *responseString =
      favicon ? @"HTTP/1.1 204 No Content\r\n"
                "Cache-Control: no-store\r\n"
                "Connection: close\r\n"
                "Content-Length: 0\r\n\r\n"
      : valid ? @"HTTP/1.1 200 OK\r\n"
              "Content-Type: text/plain; charset=utf-8\r\n"
              "Cache-Control: no-store\r\n"
              "Pragma: no-cache\r\n"
              "Connection: close\r\n"
              "Content-Length: 79\r\n\r\n"
              "Return to Crystal Lattice to finish signing in. You may close this browser tab."
            : @"HTTP/1.1 400 Bad Request\r\n"
              "Content-Type: text/plain; charset=utf-8\r\n"
              "Cache-Control: no-store\r\n"
              "Connection: close\r\n"
              "Content-Length: 15\r\n\r\n"
              "Invalid request";
  const char *response = responseString.UTF8String;
  send(connectionFd, response, strlen(response), 0);
  close(connectionFd);
  if (favicon) {
    // Safari can request this after an earlier callback while a new login binds.
    return;
  }
  [self closeListenerForFlow:flow];

  if (!valid || callbackUrl == nil) {
    NSLog(@"[BrowserAuth] Rejected localhost callback: %@",
          rejectionCode ?: @"unknown");
    [self closeFlow:flow remove:NO];
    [self emitEventType:@"failed" flowId:flow.flowId];
    return;
  }
  flow.callbackUrl = callbackUrl;
  [self cancelLifetimeTimerForFlow:flow];
  [self emitEventType:@"callback_ready" flowId:flow.flowId];
}

- (NSString *)readCallbackUrlFromConnection:(int)connectionFd
                                        flow:(CLCDesktopBrowserAuthFlow *)flow
                                       valid:(BOOL *)valid
                               rejectionCode:(NSString **)rejectionCode
{
  struct timeval timeout = {};
  timeout.tv_sec = (int)CLCAcceptedRequestTimeoutSeconds;
  setsockopt(connectionFd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
  int noSigPipe = 1;
  setsockopt(connectionFd, SOL_SOCKET, SO_NOSIGPIPE, &noSigPipe,
             sizeof(noSigPipe));

  NSMutableData *requestData = [[NSMutableData alloc] init];
  char buffer[2048];
  while (requestData.length <= CLCMaximumHeaderBytes) {
    ssize_t readCount = recv(connectionFd, buffer, sizeof(buffer), 0);
    if (readCount <= 0) {
      break;
    }
    [requestData appendBytes:buffer length:(NSUInteger)readCount];
    NSData *terminator = [@"\r\n\r\n" dataUsingEncoding:NSASCIIStringEncoding];
    if ([requestData rangeOfData:terminator
                        options:0
                          range:NSMakeRange(0, requestData.length)]
            .location != NSNotFound) {
      break;
    }
  }
  if (requestData.length == 0 ||
      requestData.length > CLCMaximumHeaderBytes) {
    *valid = NO;
    *rejectionCode = @"header_size";
    return nil;
  }

  NSString *request =
      [[NSString alloc] initWithData:requestData
                           encoding:NSASCIIStringEncoding];
  NSRange headerEnd = [request rangeOfString:@"\r\n\r\n"];
  if (request == nil || headerEnd.location == NSNotFound) {
    *valid = NO;
    *rejectionCode = @"header_encoding";
    return nil;
  }
  NSArray<NSString *> *lines =
      [[request substringToIndex:headerEnd.location]
          componentsSeparatedByString:@"\r\n"];
  NSArray<NSString *> *requestParts =
      [lines.firstObject componentsSeparatedByString:@" "];
  if (requestParts.count != 3 ||
      ![requestParts[0] isEqualToString:@"GET"] ||
      (![requestParts[2] isEqualToString:@"HTTP/1.0"] &&
       ![requestParts[2] isEqualToString:@"HTTP/1.1"])) {
    *valid = NO;
    *rejectionCode = @"request_line";
    return nil;
  }

  NSString *target = requestParts[1];
  BOOL pathMatches = [target isEqualToString:flow.callbackPath] ||
      [target hasPrefix:[flow.callbackPath stringByAppendingString:@"?"]];
  BOOL faviconTarget = [target isEqualToString:@"/favicon.ico"];
  if ((!pathMatches && !faviconTarget) || [target containsString:@"#"] ||
      [target rangeOfCharacterFromSet:
                  [NSCharacterSet whitespaceAndNewlineCharacterSet]]
              .location != NSNotFound) {
    *valid = NO;
    *rejectionCode = @"target";
    return nil;
  }

  NSString *host = nil;
  NSUInteger hostCount = 0;
  NSInteger contentLength = 0;
  BOOL transferEncodingPresent = NO;
  for (NSUInteger index = 1; index < lines.count; index += 1) {
    NSString *line = lines[index];
    if ([line hasPrefix:@" "] || [line hasPrefix:@"\t"]) {
      *valid = NO;
      *rejectionCode = @"header";
      return nil;
    }
    NSRange separator = [line rangeOfString:@":"];
    if (separator.location == NSNotFound) {
      *valid = NO;
      *rejectionCode = @"header";
      return nil;
    }
    NSString *name =
        [[line substringToIndex:separator.location] lowercaseString];
    NSString *value = [[line substringFromIndex:separator.location + 1]
        stringByTrimmingCharactersInSet:
            [NSCharacterSet whitespaceCharacterSet]];
    if ([name isEqualToString:@"host"]) {
      hostCount += 1;
      host = value;
    } else if ([name isEqualToString:@"content-length"]) {
      if (value.length == 0 ||
          [value rangeOfCharacterFromSet:
                     NSCharacterSet.decimalDigitCharacterSet.invertedSet]
                  .location != NSNotFound) {
        *valid = NO;
        *rejectionCode = @"content_length";
        return nil;
      }
      contentLength = value.integerValue;
    } else if ([name isEqualToString:@"transfer-encoding"]) {
      transferEncodingPresent = YES;
    }
  }
  NSString *expectedHost =
      [NSString stringWithFormat:@"localhost:%ld", (long)flow.port];
  if (hostCount != 1 || host == nil ||
      ![host.lowercaseString isEqualToString:expectedHost.lowercaseString]) {
    *valid = NO;
    *rejectionCode = @"host";
    return nil;
  }
  if (contentLength != 0 || transferEncodingPresent) {
    *valid = NO;
    *rejectionCode = @"request_body";
    return nil;
  }

  if (faviconTarget) {
    *valid = NO;
    *rejectionCode = @"favicon";
    return nil;
  }

  NSString *callbackUrl =
      [NSString stringWithFormat:@"http://localhost:%ld%@",
                                 (long)flow.port, target];
  NSURL *parsed = [NSURL URLWithString:callbackUrl];
  if (parsed == nil) {
    *valid = NO;
    *rejectionCode = @"callback_url";
    return nil;
  }
  *valid = YES;
  return callbackUrl;
}

- (void)emitEventType:(NSString *)type flowId:(NSString *)flowId
{
  [self sendEventWithName:CLCBrowserAuthEventName
                     body:@{ @"type" : type, @"flowId" : flowId }];
}

- (void)cancelLifetimeTimerForFlow:(CLCDesktopBrowserAuthFlow *)flow
{
  if (flow.lifetimeTimer != nil) {
    dispatch_source_cancel(flow.lifetimeTimer);
    flow.lifetimeTimer = nil;
  }
}

- (void)closeListenerForFlow:(CLCDesktopBrowserAuthFlow *)flow
{
  int listenerFd = flow.listenerFd;
  flow.listenerFd = -1;
  if (flow.acceptSource != nil) {
    // The cancellation handler owns the fd until dispatch is finished with it.
    dispatch_source_cancel(flow.acceptSource);
    flow.acceptSource = nil;
  } else if (listenerFd >= 0) {
    close(listenerFd);
  }
}

- (void)closeFlow:(CLCDesktopBrowserAuthFlow *)flow remove:(BOOL)remove
{
  [self closeListenerForFlow:flow];
  [self cancelLifetimeTimerForFlow:flow];
  flow.callbackUrl = nil;
  if (remove) {
    [self.flows removeObjectForKey:flow.flowId];
  }
}

- (void)closeAllFlows
{
  NSArray<CLCDesktopBrowserAuthFlow *> *flows = self.flows.allValues;
  for (CLCDesktopBrowserAuthFlow *flow in flows) {
    [self closeFlow:flow remove:NO];
  }
  [self.flows removeAllObjects];
}

@end